// chatEngine — deterministic, keyword-grounded answers for "Ask Punch".
//
// This is NOT a language model: it's a small rule list matched against
// asietContent.js, the same facts shown in the detail panels. That's a
// deliberate choice for a reception kiosk — every answer is traceable to a
// verified fact, so Punch never invents a phone number or a deadline.
// This engine is not being replaced. A locally-hosted, retrieval-grounded
// model (Kiosk/ragd/, punch-ragd) now sits BEHIND it: these rules answer
// first, and only a question that matches nothing here is passed on — which
// is why getResponse reports `matched`. A hosted LLM API was ruled out
// because it bills per call, a real recurring cost to the college
// (Architecture/ARCHITECTURE.md §5).

import {
  institution, accreditations, leadership, contact, programs,
  facilities, innovationCenters, clubs, admissions, grievance, getCarouselSlides,
  facultyDirectory,
} from './asietContent.js';

function hasAny(query, words) {
  return words.some((w) => query.includes(w));
}

// Full department names/codes are specific enough to match safely with a
// plain substring check — deliberately excludes ambiguous 2-letter codes
// like "CE"/"ME" that collide with ordinary English ("me", "the").
const DEPT_ALIASES = {
  CE: ['civil'],
  CSE: ['computer science', 'cse'],
  AIDS: ['artificial intelligence', 'data science', 'ai&ds', 'ai & ds', 'aids'],
  ECE: ['electronics & communication', 'electronics and communication', 'ece'],
  EEE: ['electrical & electronics', 'electrical and electronics', 'eee'],
  EBE: ['biomedical', 'ebe'],
  ME: ['mechanical'],
  'R&A': ['robotics', 'automation'],
  MBA: ['business school', 'mba'],
  MCA: ['computer applications', 'mca'],
  BSH: ['basic science', 'humanities'],
};

function findDepartment(query) {
  return facultyDirectory.find((dept) => (DEPT_ALIASES[dept.key] || []).some((alias) => query.includes(alias)));
}

// Session memory — deliberately tiny and rule-based, NOT an LLM (see file
// header): just enough state to resolve a short, spoken-style follow-up
// ("what about CSE?") against the department named in the PREVIOUS turn,
// so a visitor doesn't have to repeat the full question every time. This
// is the whole "context" this engine keeps — add a field only when a
// concrete follow-up needs it, same discipline the rule list follows.
const FOLLOWUP_CUE = /^(what about|how about|and what about|and|also|what's|whats)\b/;

export function createChatContext() {
  return { lastTopic: null, lastDeptKey: null };
}

function resolveDepartment(query, ctx) {
  const explicit = findDepartment(query);
  if (explicit) return explicit;
  // Only borrow the previous turn's department for a short, clearly-a-
  // follow-up phrasing ("what about ECE?") right after a HOD/faculty
  // question — never for an unrelated query that merely happens not to
  // name a department, which would silently answer about the wrong dept.
  if (ctx?.lastTopic === 'hod' && ctx.lastDeptKey && FOLLOWUP_CUE.test(query)) {
    return facultyDirectory.find((d) => d.key === ctx.lastDeptKey) || null;
  }
  return null;
}

const rules = [
  {
    id: 'hod',
    // \bhod\b avoids matching "hod" inside ordinary words like "method".
    test: (q, ctx) => {
      const hasHodKeyword = /\bhod\b/.test(q) || hasAny(q, ['head of department', 'head of the department', 'who teaches', 'faculty', 'professor']);
      if (hasHodKeyword) return !!resolveDepartment(q, ctx);
      // No HOD-ish keyword at all: only counts as a follow-up when the
      // PREVIOUS turn was itself a HOD answer and this turn names a
      // department outright ("what about CSE?") — otherwise "what about
      // the library?" would wrongly try to answer a HOD question.
      return ctx?.lastTopic === 'hod' && FOLLOWUP_CUE.test(q) && !!findDepartment(q);
    },
    respond: (q, ctx) => {
      const dept = resolveDepartment(q, ctx) || findDepartment(q);
      return `${dept.hod} is the Head of the ${dept.name} department, which has ${dept.members.length} faculty members. Find the full list under Academics & Programs on the home screen.`;
    },
  },
  {
    id: 'greeting',
    test: (q) => hasAny(q, ['hello', 'hi', 'hey', 'good morning', 'good afternoon', 'good evening']),
    respond: () => "Hi, I'm Punch! Ask me about admissions, programs, campus facilities, events, or how to find your way around ASIET.",
  },
  {
    id: 'thanks',
    test: (q) => hasAny(q, ['thank', 'thanks', 'thank you']),
    respond: () => "You're welcome! Let me know if there's anything else you'd like to know about ASIET.",
  },
  {
    id: 'location',
    test: (q) => hasAny(q, ['where is asiet', 'address', 'location', 'directions', 'how to reach', 'how do i get']),
    respond: () => `ASIET is at ${institution.address}. It's ${institution.landmarks.join(' and ')}.`,
  },
  {
    id: 'library',
    test: (q) => hasAny(q, ['library', 'books', 'reading room']),
    respond: () => 'The Central Library at ASIET offers reference and digital sections with e-journals and e-resources. For current hours and membership, please check with the library counter.',
  },
  {
    id: 'hostel',
    test: (q) => hasAny(q, ['hostel', 'accommodation', 'stay on campus', 'dormitory']),
    respond: () => 'ASIET has separate Boys\' and Girls\' Hostels on campus. Visit the Admissions Office for hostel fees and allotment details.',
  },
  {
    id: 'departments',
    test: (q) => hasAny(q, ['department', 'branch', 'branches', 'b.tech', 'btech', 'courses', 'programs', 'programmes', 'engineering courses']),
    respond: () => `ASIET offers B.Tech in: ${programs.ug.map((p) => p.name).join(', ')}. At the postgraduate level there's M.Tech in ${programs.pg.map((p) => p.name).join(', ')}, plus ${programs.business.map((p) => p.name).join(' and ')}.`,
  },
  {
    id: 'phd',
    test: (q) => hasAny(q, ['phd', 'doctoral', 'doctorate', 'research program']),
    respond: () => `ASIET offers PhD programs in: ${programs.phd.join(', ')}.`,
  },
  {
    id: 'admissions',
    test: (q) => hasAny(q, ['admission', 'apply', 'how do i join', 'enroll', 'enrolment', 'enrollment', 'counselling', 'counseling']),
    respond: () => `${admissions.notes[0]} Apply at ${admissions.portal}, or call UG Admissions at ${contact.lines.find((l) => l.label === 'UG Admissions')?.value}.`,
  },
  {
    id: 'fees',
    test: (q) => hasAny(q, ['fee', 'fees', 'tuition', 'cost', 'scholarship']),
    respond: () => 'Fee structure and scholarship details vary by program and category — the Admissions Office can give you the current figures. Call ' + contact.lines.find((l) => l.label === 'UG Admissions')?.value + ' for UG, or visit the admissions portal.',
  },
  {
    id: 'placements',
    test: (q) => hasAny(q, ['placement', 'placements', 'job', 'recruit', 'package', 'salary']),
    respond: () => "I don't have verified placement statistics on hand right now — please check with the Training & Placement Cell or the latest figures on www.adishankara.ac.in.",
  },
  {
    id: 'principal',
    test: (q) => hasAny(q, ['principal', 'who runs', 'management', 'trustee', 'ceo', 'director']),
    respond: () => leadership.map((l) => `${l.name} — ${l.role}`).join('. ') + '.',
  },
  {
    id: 'contact',
    test: (q) => hasAny(q, ['contact', 'phone number', 'phone', 'call', 'email']),
    respond: () => `You can reach ASIET at ${contact.phones[0]} or email ${contact.email}.`,
  },
  {
    id: 'accreditation',
    test: (q) => hasAny(q, ['naac', 'nba', 'accredit', 'ranking', 'rank', 'aicte', 'ktu']),
    respond: () => accreditations.map((a) => a.label + (a.detail ? ` (${a.detail})` : '')).join('. ') + '.',
  },
  {
    id: 'innovation',
    test: (q) => hasAny(q, ['startup', 'incubat', 'innovation', 'fab lab', 'fablab', 'iedc', 'tbi']),
    respond: () => `ASIET's innovation ecosystem includes ${innovationCenters.map((c) => c.label).join(', ')}.`,
  },
  {
    id: 'clubs',
    test: (q) => hasAny(q, ['club', 'clubs', 'extracurricular', 'student activities']),
    respond: () => `ASIET has ${clubs.length}+ student clubs and chapters, including ${clubs.slice(0, 6).join(', ')} and more.`,
  },
  {
    id: 'events',
    test: (q) => hasAny(q, ['event', 'events', 'fest', 'happening', 'news', 'whats new', "what's new"]),
    respond: () => {
      const now = new Date();
      const allEvents = getCarouselSlides(now).filter((e) => e.kind === 'event');
      const upcoming = allEvents.filter((e) => new Date(e.date) >= now);
      if (upcoming.length > 0) {
        return 'Coming up: ' + upcoming.map((e) => `${e.title} (${e.dateLabel})`).join(', ') + '.';
      }
      if (allEvents.length > 0) {
        return 'Recent campus events: ' + allEvents.slice(0, 3).map((e) => `${e.title} (${e.dateLabel})`).join(', ') + '.';
      }
      return 'There are no events on the calendar right now — check back soon.';
    },
  },
  {
    id: 'facilities',
    test: (q) => hasAny(q, ['facility', 'facilities', 'canteen', 'food', 'gym', 'atm', 'bank', 'wellness', 'clinic']),
    respond: () => `On campus you'll find ${facilities.map((f) => f.label).join(', ')}.`,
  },
  {
    id: 'grievance',
    test: (q) => hasAny(q, ['grievance', 'complaint', 'report issue', 'report an issue', 'ragging', 'harassment']),
    respond: () => `Students can report issues using the Grievance button on the home screen, through the ETlab portal (${grievance.portal}), or by emailing ${grievance.email} (${grievance.chairman}, SGRC).`,
  },
  {
    id: 'who-are-you',
    test: (q) => hasAny(q, ['who are you', 'what are you', 'your name']),
    respond: () => "I'm Punch, ASIET's AI receptionist — here to help you find your way around campus, answer questions about admissions, academics and events.",
  },
];

export const FALLBACK = `I don't have an exact answer for that yet. Please ask at the reception desk, call ${contact.phones[0]}, or visit ${institution.website} for more.`;

// Returns { reply, context, matched }: context is the caller's cue to carry forward
// into the NEXT call (see ChatFrame.jsx) — this function stays a pure
// function of (query, context) in, (reply, nextContext) out, same as
// Animation/'s state machine is pure in (now_s, face) -> RenderParams:
// deterministic and easy to test without any React/session machinery.
export function getResponse(rawQuery, context = createChatContext()) {
  const query = rawQuery.toLowerCase().trim();
  const ctx = context || createChatContext();
  // `matched` tells the caller whether a rule actually answered. It is the
  // only signal ChatFrame uses to decide whether to consult punch-ragd, so it
  // must be false for every path that returns FALLBACK — including the empty
  // query, which punch-ragd would refuse anyway.
  if (!query) return { reply: FALLBACK, context: ctx, matched: false };
  const match = rules.find((r) => r.test(query, ctx));
  if (!match) return { reply: FALLBACK, context: ctx, matched: false }; // unmatched turn keeps prior context, doesn't wipe it
  const reply = match.respond(query, ctx);
  const dept = match.id === 'hod' ? (resolveDepartment(query, ctx) || findDepartment(query)) : null;
  const nextContext = {
    lastTopic: match.id,
    lastDeptKey: dept ? dept.key : ctx.lastDeptKey,
  };
  return { reply, context: nextContext, matched: true };
}

export const SUGGESTED_QUESTIONS = [
  { label: 'Where is the library?', icon: 'book-open' },
  { label: 'Who is the HOD of CSE?', icon: 'users' },
  { label: "What's the next college event?", icon: 'calendar' },
  { label: 'How do I apply for admission?', icon: 'clipboard-list' },
];
