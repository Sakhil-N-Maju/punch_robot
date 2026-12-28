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
  facilities, innovationCenters, clubs, clubDetails, ieee, socialServiceDetails, studentSupportDetails,
  admissions, grievance, placement, helplines, campusFests, getCarouselSlides,
  facultyDirectory,
} from './asietContent.js';
import { WAYFINDING, findPlace } from './places.js';
import { localSkill } from './localSkills.js';
import { personReply } from './people.js';

// Whole-word matching. Plain substring matching made "hi" fire inside
// "machine" and "phone" inside "telephone", so general questions got the
// greeting or the college phone number and never reached the fallback model.
// A trailing * matches a stem ("incubat*"); otherwise plurals are allowed.
const patternCache = new Map();
function pattern(word) {
  if (!patternCache.has(word)) {
    const stem = word.endsWith('*');
    const body = (stem ? word.slice(0, -1) : word).replace(/[.+?^${}()|[\]\\]/g, '\\$&');
    patternCache.set(word, new RegExp(`(?<![a-z0-9])${body}${stem ? '' : '(s|es)?(?![a-z0-9])'}`));
  }
  return patternCache.get(word);
}

function hasAny(query, words) {
  return words.some((w) => pattern(w).test(query));
}

// Words like "bank", "open", "bus" or "gate" are about ASIET only when the
// question says so. Without that context they belong to the general path.
const CAMPUS_CONTEXT = /\b(asiet|adi shankara|college|campus|institute|institution|here|your|you (have|offer|provide)|(is|are) there|coming up|upcoming|this (week|month|year))\b|\bthe (library|canteen|hostel|gym|atm|bank|clinic|office)\b/;
const BARE_BLOCKERS = /^(what (is|are|was|a)|who (is|was)|why|how|explain|define|tell|can)\b/;

// Directions to somewhere inside the college are not the college's address.
const INSIDE_PLACE = /\b(library|canteen|hostel|labs?|office|toilet|washroom|restroom|gym|atm|bank|parking|auditorium|hall|block|department|clinic|ground|reception|admissions?|scholarships?)\b/;

function about(q, strong, weak = []) {
  if (hasAny(q, strong)) return true;
  if (!hasAny(q, weak)) return false;
  if (CAMPUS_CONTEXT.test(q)) return true;
  const words = q.replace(/[?.!,]+/g, '').split(/\s+/).filter(Boolean);
  // A touchscreen visitor types "events" or "who is the director".
  if (words.length <= 3 && !BARE_BLOCKERS.test(q)) return true;
  return weak.some((w) => new RegExp(`^(who|where)('s| is) (the )?${w.replace('*', '')}\\??$`).test(q));
}

// Full department names/codes are specific enough to match safely with a
// plain substring check — deliberately excludes ambiguous 2-letter codes
// like "CE"/"ME" that collide with ordinary English ("me", "the").
const DEPT_ALIASES = {
  CE: ['civil'],
  // "c department" is how the speech model heard "CSE department".
  CSE: ['computer science', 'cse', 'cs department', 'c department'],
  AIDS: ['artificial intelligence', 'data science', 'ai&ds', 'ai & ds', 'ai and ds', 'ai department', 'ai dept', 'aids'],
  ECE: ['electronics & communication', 'electronics and communication', 'electronics communication', 'electronics', 'ece'],
  EEE: ['electrical & electronics', 'electrical and electronics', 'electrical electronics', 'electrical', 'eee'],
  EBE: ['electronics & biomedical', 'electronics and biomedical', 'biomedical', 'ebe'],
  ME: ['mechanical'],
  'R&A': ['robotics', 'automation'],
  MBA: ['business school', 'mba'],
  MCA: ['computer applications', 'mca'],
  BSH: ['basic science', 'humanities'],
};

// Every department named, in the order it was said. Longer names are matched
// first and blanked, so "electrical and electronics" is not also read as ECE.
const ALIASES_BY_LENGTH = Object.entries(DEPT_ALIASES)
  .flatMap(([key, words]) => words.map((word) => ({ key, word })))
  .sort((a, b) => b.word.length - a.word.length);

function findDepartments(query) {
  let rest = query;
  const found = new Map();
  for (const { key, word } of ALIASES_BY_LENGTH) {
    const match = pattern(word).exec(rest);
    if (!match) continue;
    if (!found.has(key) || match.index < found.get(key)) found.set(key, match.index);
    rest = rest.slice(0, match.index) + ' '.repeat(match[0].length) + rest.slice(match.index + match[0].length);
  }
  return [...found]
    .sort((a, b) => a[1] - b[1])
    .map(([key]) => facultyDirectory.find((d) => d.key === key))
    .filter(Boolean);
}

function findDepartment(query) {
  return findDepartments(query)[0];
}

const CAMPUS_DIRECTORY_ITEMS = [...clubDetails, ...socialServiceDetails, ...studentSupportDetails];

function findCampusDirectoryItem(query) {
  // "IEEE 754" is a number standard, not our student branch.
  if (/\bieee\s*\d/.test(query)) return undefined;
  return CAMPUS_DIRECTORY_ITEMS.find((item) => {
    const label = item.label.toLowerCase();
    // "SEEM" is also an everyday word.
    return label === 'seem' ? about(query, [], [label]) : hasAny(query, [label]);
  });
}

// Session memory — deliberately tiny and rule-based, NOT an LLM (see file
// header): just enough state to resolve a short, spoken-style follow-up
// ("what about CSE?") against the department named in the PREVIOUS turn,
// so a visitor doesn't have to repeat the full question every time. This
// is the whole "context" this engine keeps — add a field only when a
// concrete follow-up needs it, same discipline the rule list follows.
const FOLLOWUP_CUE = /^((ok|okay|so|then|and|now|thank you|thanks)[\s,]+)*(what about|how about|and|also|what's|whats|then|i (also )?(want|wanted|would like|need) to know|(can you )?tell me (also )?about)\b|\b(as well|also|too)\b/;

export function createChatContext() {
  return { lastTopic: null, lastDeptKey: null };
}

// A question about something else that happens to name a department.
const OTHER_TOPIC = /\b(courses?|seats?|intake|labs?|placements?|fees?|admissions?|syllabus|eligib\w*|where|events?|clubs?|scope|careers?|what (is|does))\b/;

// Right after a HoD answer, naming another department asks for its HoD.
function isHodFollowUp(q, ctx) {
  if (ctx?.lastTopic !== 'hod' || OTHER_TOPIC.test(q) || !findDepartment(q)) return false;
  return FOLLOWUP_CUE.test(q) || /\bdepartments?\b/.test(q) || q.split(/\s+/).length <= 4;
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

const FEES_REPLY = `For anything about fees, please contact the college office. Visit during working hours (${institution.workingHours}) or call ${contact.phones[0]}.`;

const ABOUT_REPLY = `${institution.name} (ASIET) in Kalady was founded in 2001 under the ${institution.trust}. It is affiliated to KTU, AICTE approved, NBA accredited and NAAC 'A' grade, and offers B.Tech, M.Tech, MBA and MCA programmes, with hostels, college buses and a placement cell.`;

const ABOUT_US = '(asiet|adi shankara|(this|the|your|our) (college|institute)|here)';
const ABOUT_ASKED = [
  new RegExp(`\\bwhy (should|would) (i|we|someone|a student) (come|go|join|choose|study|take admission)( to| at| in)? ${ABOUT_US}\\b`),
  new RegExp(`\\bwhy (choose|join) ${ABOUT_US}\\b`),
  new RegExp(`^((can|could) you )?(please )?(describe|tell me (more )?about|what (do you know )?about|what is) ${ABOUT_US}[\\s?.!]*$`),
  /\b(good )?(qualities|strengths|highlights) (of|about) (this|the college|this college|asiet|adi shankara)\b/,
];

// Speech recognition writes the college's name in several ways.
function asWritten(query) {
  return query
    .replace(/\ba[-. ]+s[-. ]+i[-. ]+e[-. ]+t\b\.?/g, 'asiet')
    .replace(/\b(a ?d[ei] ?s[h]?[ae]ng[h]?[ae]ra|adi ?sankara|aadi ?shankara|adishankara)\b/g, 'adi shankara');
}

const rules = [
  {
    id: 'correction',
    test: (q) => /^(but |no[\s,]+|hey[\s,]+)*(you (just )?(told|said)\b|that('s| is) (wrong|not (right|true|correct))|you('re| are) wrong)/.test(q),
    respond: (q) => {
      const named = /\b(hod|head(s|ed)?|in[ -]?charge|authority)\b/.test(q) ? findDepartments(q) : [];
      if (named.length) return `Sorry if I said otherwise. ${named.map((d) => `${d.hod} heads ${d.name}`).join(', and ')}.`;
      return 'Sorry, that may have been wrong. Please rely on the faculty list under Academics & Programs, or ask at the reception desk.';
    },
  },
  {
    id: 'about',
    test: (q) => ABOUT_ASKED.some((re) => re.test(q)),
    respond: () => ABOUT_REPLY,
  },
  {
    id: 'wayfinding',
    test: (q) => WAYFINDING.test(q) && !!findPlace(q),
    respond: (q) => {
      const p = findPlace(q);
      return `${p.label} is in ${p.where}. Tap "Show me the way" to see the route from here.`.replace('is in across the campus', 'is across the campus');
    },
    action: (q) => {
      const p = findPlace(q);
      return { type: 'map', floor: p.floor, room: p.room, block: p.block };
    },
  },
  {
    // The college office answers every money question; the robot quotes no
    // fee figures. Keep this above any rule that could answer a fee question.
    id: 'fees',
    test: (q) => /\b(fees?|tuition)\b/.test(q)
      || (/\b(costs?|(?<!\bin[ -])charges?|rent|deposit|price|how much (is|does|for|to))\b/.test(q)
        && /\b(hostel|mess|college|asiet|course|admission|study|studying|quota|bus|b\.? ?tech|m\.? ?tech|mba|mca|cse|ece|eee|ebe|civil|mechanical)\b/.test(q)),
    respond: () => FEES_REPLY,
  },
  {
    id: 'hod',
    // \bhod\b avoids matching "hod" inside ordinary words like "method".
    test: (q, ctx) => {
      const hasHodKeyword = /\bhod\b/.test(q) || hasAny(q, ['head of department', 'head of the department', 'who teaches', 'faculty', 'professor'])
        || (/\b(in[ -]?charge|authority|authorities|heads?)\b/.test(q) && /\b(department|dept)\b/.test(q));
      // Asked who heads "the department" but no name was caught: ask which one,
      // rather than letting a later rule answer a different question.
      const asksForHead = /\bhod\b|\bhead of (the )?department\b|\b(in[ -]?charge|authority|authorities|heads?)\b.{0,30}\b(department|dept)\b/.test(q);
      if (hasHodKeyword) return !!resolveDepartment(q, ctx) || asksForHead;
      // No HOD-ish keyword at all: only counts as a follow-up when the
      // PREVIOUS turn was itself a HOD answer and this turn names a
      // department outright ("what about CSE?") — otherwise "what about
      // the library?" would wrongly try to answer a HOD question.
      return isHodFollowUp(q, ctx);
    },
    respond: (q, ctx) => {
      const named = findDepartments(q);
      if (named.length > 1) {
        return `${named.map((d) => `${d.hod} heads ${d.name}`).join(', and ')}.`;
      }
      const dept = resolveDepartment(q, ctx);
      if (!dept) return 'Which department do you mean? Please ask again with its name, for example "Who is the head of the Civil department?"';
      return `${dept.hod} is the Head of the ${dept.name} department, which has ${dept.members.length} faculty members. Find the full list under Academics & Programs on the home screen.`;
    },
  },
  {
    id: 'person',
    test: (q) => !!personReply(q),
    respond: (q) => personReply(q),
  },
  {
    id: 'greeting',
    test: (q) => /^(hello|hi|hey|good (morning|afternoon|evening))\b[\s,!.]*(punch|there)?[\s,!.?]*(how are you)?[\s?!.]*$/.test(q),
    respond: () => "Hi, I'm Punch! Ask me about admissions, programs, campus facilities, placements, bus routes, events, or how to find your way around ASIET.",
  },
  {
    id: 'thanks',
    test: (q) => /^(ok(ay)?[\s,]+)?(thank you|thanks|thank u)\b( (so|very) much| a lot| punch)?[\s!.]*$/.test(q),
    respond: () => "You're welcome! Let me know if there's anything else you'd like to know about ASIET.",
  },
  {
    id: 'location',
    test: (q) => !INSIDE_PLACE.test(q) && (/\b(where is (asiet|the college|adi shankara)|location of (asiet|the college)|(how (do|can|to) (i |we )?(get|reach|go)( to)?|directions to|reach) (asiet|the college|college|kalady|campus|adi shankara))\b/.test(q) || about(q, ['college address'], ['address', 'location', 'directions'])),
    respond: () => `ASIET is at ${institution.address}. It's ${institution.landmarks.join(' and ')}.`,
  },
  {
    id: 'library',
    test: (q) => about(q, ['where is the library', 'library timing', 'library hour'], ['library', 'books', 'reading room'])
      // Asking for a book is asking for the library, even if the word is not said.
      || /\b(borrow|renew|return)(ing)?\b.{0,40}\b(text ?)?books?\b/.test(q),
    respond: () => 'The Central Library is open 8:00 AM to 8:00 PM, with reference and digital sections, e-journals and e-resources. It is not marked on my map yet, so please ask at the reception desk for the way.',
  },
  {
    id: 'hostel',
    test: (q) => about(q, ['hostel'], ['accommodation', 'stay on campus', 'dormitory', 'warden', 'mess']),
    respond: () => 'ASIET has separate Boys\' (340 seats: Senior + First-Year) and Ladies\' (300+ capacity, AC & Non-AC) hostels on campus. For hostel fees, please contact the college office. Boys Chief Warden: Dr. Eldose K. K. (+91 98476 64564); Ladies Chief Warden: Prof. Archana Aniyan (+91 94469 44885).',
  },
  {
    id: 'transport',
    test: (q) => about(q, ['college bus', 'bus route', 'college transport'], ['bus', 'transport', 'commute', 'vehicle']),
    respond: () => 'ASIET operates 30 college buses serving ~60% of commuting students across Ernakulam and Thrissur corridors — including Aluva (Ponjassery), Fort Kochi, Tripunithura, Valanjambalam, Kangarapady, Kothamangalam, Muvattupuzha, Piravam, Irinjalakkuda, Kodungalloor, Mala, and Thuravoor. See Campus Life → Transportation for the full route list.',
  },
  {
    id: 'timings',
    test: (q) => about(q, ['working hours', 'office hours', 'when does college', 'college timing'], ['timing', 'open', 'hours']),
    respond: () => `ASIET working hours are ${institution.workingHours}. The Central Library is open 8:00 AM – 8:00 PM, and the central Canteen serves 8:00 AM – 5:30 PM.`,
  },
  {
    id: 'departments',
    test: (q) => !/\b(fees?|tuition|cost)\b/.test(q) && about(q, ['b.tech', 'btech', 'engineering courses', 'you offer'], ['department', 'branch', 'courses', 'programs', 'programmes']),
    respond: () => `ASIET offers B.Tech in: ${programs.ug.map((p) => p.name).join(', ')}. At the postgraduate level there's M.Tech in ${programs.pg.map((p) => p.name).join(', ')}, plus ${programs.business.map((p) => p.name).join(' and ')}.`,
  },
  {
    id: 'phd',
    test: (q) => about(q, ['phd', 'doctoral', 'doctorate'], ['research program']),
    respond: () => `ASIET offers PhD programs in: ${programs.phd.join(', ')}.`,
  },
  {
    id: 'admissions',
    test: (q) => about(q, ['admission', 'how do i join', 'how to apply', 'how do i apply', 'how can i apply', 'keam', 'kmat', 'cmat'], ['apply', 'enroll', 'enrolment', 'enrollment', 'counselling', 'counseling', 'gate', 'eligibility', 'nri']),
    respond: () => `${admissions.notes[0]} B.Tech requires ≥45% in PCM + KEAM rank (15% NRI quota exempt from entrance test); M.Tech accepts GATE/CGPA ≥6.0; MBA accepts CAT/CMAT/KMAT; MCA admits via LBS. Apply at ${admissions.portal} or call +91 90722 20682.`,
  },
  {
    id: 'scholarship',
    test: (q) => about(q, ['scholarship', 'freeship'], ['stipend']),
    respond: () => `ASIET awards Merit & Academic Scholarships, Merit-cum-Means support, Sports & IEDC/TBI incentives, and AICTE 24-month GATE scholarships for M.Tech. For fee details, please contact the college office.`,
  },
  {
    id: 'placements',
    test: (q) => about(q, ['placement'], ['job', 'recruit*', 'package', 'salary', 'training', 'career']),
    respond: () => `${placement.overview} Students also get 70+ employability add-on courses plus Cambridge BEC & OET training. Contact ${placement.dean} (Dean) or ${placement.coordinator} at ${placement.mobile} / ${placement.email}.`,
  },
  {
    id: 'principal',
    test: (q) => about(q, ['principal', 'managing trustee'], ['who runs', 'management', 'trustee', 'ceo', 'director']),
    respond: () => leadership.map((l) => `${l.name} — ${l.role}`).join('. ') + '.',
  },
  {
    id: 'ieee',
    test: (q) => !/ieee\s*\d|standard/.test(q) && about(q, ['ieee'], ['student branch', 'mtt-s', 'embs', 'branch counselor']),
    respond: () => `${ieee.summary} Branch Counselor: ${ieee.counselor}. Active chapters include ${ieee.societies.join(', ')}. Highlights: ${ieee.highlights.slice(0, 2).join('; ')}. See Campus Life → IEEE Student Branch for awards and photos.`,
  },
  {
    id: 'anti-ragging',
    test: (q) => about(q, ['ragging', 'ragged', 'anti-ragging', 'antiragging', 'anti ragging', 'ktu helpline'], ['helpline']),
    respond: () => `For urgent anti-ragging support, call the 24×7 National Helpline at ${helplines[0].value} (antiraging@aicte-india.org), ASIET Coordinator ${helplines[1].detail.split(' (')[0]} at ${helplines[1].value}, or KTU Helpline at ${helplines[4].value}.`,
  },
  {
    id: 'campus-directory-item',
    test: (q) => !!findCampusDirectoryItem(q) && !hasAny(q, ['hod', 'faculty', 'professor']),
    respond: (q) => {
      const item = findCampusDirectoryItem(q);
      return `${item.label}: ${item.summary} (${item.highlights?.[0] || item.detail}). See Campus Life for full details.`;
    },
  },
  {
    id: 'contact',
    test: (q) => about(q, ['contact number', 'phone number', 'contact details', 'how to contact', 'contact you', 'contact the'], ['contact', 'phone', 'call', 'email', 'reception']),
    respond: () => `You can reach ASIET Reception at +91 90722 20681, Admissions at +91 90722 20682, landline ${contact.phones[0]}, or email ${contact.email}. Working hours: ${institution.workingHours}.`,
  },
  {
    id: 'fests',
    test: (q) => about(q, ['ashwamedha', 'tech fest', 'cultural fest', 'exam cell'], ['brahma', 'young scientist']),
    respond: () => `ASIET's flagship festivals and awards include ${campusFests.map((f) => f.name).join(', ')}. An Internal Examination Cell oversees continuous assessment, question moderation, and exam grievance redressal.`,
  },
  {
    id: 'accreditation',
    test: (q) => about(q, ['naac', 'accredit*', 'aicte', 'ktu', 'kirf'], ['nba', 'ranking', 'rank']),
    respond: () => accreditations.map((a) => a.label + (a.detail ? ` (${a.detail})` : '')).join('. ') + '.',
  },
  {
    id: 'innovation',
    test: (q) => about(q, ['fab lab', 'fablab', 'iedc', 'tbi'], ['startup', 'incubat*', 'innovation']),
    respond: () => `ASIET's innovation ecosystem includes ${innovationCenters.map((c) => c.label).join(', ')}.`,
  },
  {
    id: 'clubs',
    test: (q) => about(q, ['extracurricular', 'student activities'], ['club', 'social service', 'student support']),
    respond: () => `ASIET has ${clubs.length} student clubs & chapters (including ${clubs.slice(0, 6).join(', ')}), plus Social Service Initiatives (NSS, Bhoomithra Sena, Unnat Bharat Abhiyan, ASAAD Sena, Bhumi Club) and Student Support cells. Tap any item in Campus Life to view full details.`,
  },
  {
    id: 'events',
    test: (q) => about(q, [], ['event', 'fest', 'happening', 'news', 'whats new', "what's new"]),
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
    test: (q) => about(q, ['canteen'], ['facility', 'facilities', 'food', 'gym', 'atm', 'bank', 'wellness', 'clinic']),
    respond: () => `On campus you'll find ${facilities.map((f) => f.label).join(', ')}.`,
  },
  {
    id: 'grievance',
    test: (q) => about(q, ['grievance', 'ragging', 'harassment', 'complaint', 'complain', 'report issue', 'report an issue']),
    respond: () => `Students can report issues using the Grievance button on the home screen, through the ETlab portal (${grievance.portal}), or by emailing ${grievance.email} (${grievance.chairman}, SGRC).`,
  },
  {
    id: 'who-are-you',
    test: (q) => /\b(who|what) are you[\s?!.]*$|\bwhat('s| is) your name\b|^your name\b/.test(q),
    respond: () => "I'm Punch, ASIET's AI receptionist — here to help you find your way around campus, answer questions about admissions, academics and events.",
  },
  {
    id: 'who-made-you',
    test: (q) => hasAny(q, ['who made you', 'who built you', 'who created you']),
    respond: () => "I was built by students of ASIET's Department of Artificial Intelligence and Data Science.",
  },
  {
    id: 'how-are-you',
    test: (q) => hasAny(q, ['how are you', 'sugamano']),
    respond: () => "I'm doing well, thank you! How can I help you at ASIET?",
  },
  {
    id: 'help',
    test: (q) => hasAny(q, ['what can you do', 'what can i ask']) || q === 'help',
    respond: () => 'I can answer questions about admissions, programs, faculty, placements, hostels, buses and events, and show you the way to places on campus.',
  },
];

export const FALLBACK = `I don't have an exact answer for that yet. Please ask at the reception desk, call ${contact.phones[0]}, or visit ${institution.website} for more.`;

// Returns { reply, context, matched }: context is the caller's cue to carry forward
// into the NEXT call (see ChatFrame.jsx) — this function stays a pure
// function of (query, context) in, (reply, nextContext) out, same as
// Animation/'s state machine is pure in (now_s, face) -> RenderParams:
// deterministic and easy to test without any React/session machinery.
export function getResponse(rawQuery, context = createChatContext()) {
  const query = asWritten(rawQuery.toLowerCase().trim());
  const ctx = context || createChatContext();
  // `matched` tells the caller whether a rule actually answered. It is the
  // only signal ChatFrame uses to decide whether to consult punch-ragd, so it
  // must be false for every path that returns FALLBACK — including the empty
  // query, which punch-ragd would refuse anyway.
  if (!query) return { reply: FALLBACK, context: ctx, matched: false };
  // Emergencies, the clock and arithmetic: offline, before any rule.
  const skill = localSkill(query);
  if (skill) return { reply: skill.reply, context: ctx, matched: true, rule: skill.id, action: null };
  const match = rules.find((r) => r.test(query, ctx));
  if (!match) return { reply: FALLBACK, context: ctx, matched: false }; // unmatched turn keeps prior context, doesn't wipe it
  const reply = match.respond(query, ctx);
  const dept = match.id === 'hod' ? (resolveDepartment(query, ctx) || findDepartment(query)) : null;
  const nextContext = {
    lastTopic: match.id,
    lastDeptKey: dept ? dept.key : ctx.lastDeptKey,
  };
  return { reply, context: nextContext, matched: true, rule: match.id, action: match.action ? match.action(query) : null };
}

export const SUGGESTED_QUESTIONS = [
  { label: 'Where is the library?', icon: 'book-open' },
  { label: 'Who is the HOD of CSE?', icon: 'users' },
  { label: "What's the next college event?", icon: 'calendar' },
  { label: 'How do I apply for admission?', icon: 'clipboard-list' },
  { label: 'Where are the college buses?', icon: 'bus' },
  { label: 'Tell me about placements', icon: 'briefcase' },
];
