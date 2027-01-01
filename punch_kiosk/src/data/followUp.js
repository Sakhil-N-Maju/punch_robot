// Short-term memory for the chat: what the visitor was asking about (the
// subject) and what they wanted to know about it (the aspect). A follow-up
// that leaves one of them out is written out in full, and the ordinary rules
// then answer it:
//
//   "tell me about cse", "how many seats"      -> "how many seats in cse"
//   "how many seats in ece", "what about civil" -> "how many seats in civil"
//
// No model is involved. Nothing outlives the chat screen (ChatFrame.jsx).
import { FESTS, placeAsked } from './vocabulary.js';

const ASPECTS = [
  ['hod', /\b(hod|heads?|in[ -]?charge)\b/],
  ['warden', /\bwardens?\b/],
  ['seats', /\b(seats?|intake)\b/],
  ['labs', /\b(labs?|laborator(y|ies))\b/],
  ['achievements', /\b(achievements?|awards?|prizes?)\b/],
  ['projects', /\bprojects?\b/],
  ['clubs', /\bclubs?\b/],
  ['companies', /\b(compan(y|ies)|recruiters?|came|come|visited)\b/],
  ['package', /\b(package|salary|highest|average)\b/],
  ['faculty', /\b(faculty|teachers?|professors?)\b/],
  ['rules', /\brules?\b/],
  ['food', /\b(food|menu|mess|eat)\b/],
  ['fees', /\b(fees?|costs?|charges?|price|much)\b/],
  ['admission', /\b(admissions?|join|apply|eligib\w*|qualifications?|get in)\b/],
  ['contact', /\b(phone|mobile|numbers?|e-?mail|contact|call|reach)\b/],
  ['where', /\b(where|location|located|office|room|cabin)\b/],
  ['department', /\bwhich department\b/],
  ['started', /\b(started|established|founded)\b/],
  ['time', /\b(when|time|timings?|open(s|ing)?|clos(e|es|ing)|hours?|dates?)\b/],
  ['more', /\b(more|details?)\b/],
];
const FILLER = /\b(what|whats|who|whos|which|how|many|and|so|ok|okay|then|also|now|about|about it|the|a|an|of|for|in|at|on|to|from|is|are|was|were|be|do|does|did|will|can|could|should|i|we|you|me|my|it|its|that|this|there|they|them|their|theirs|he|she|his|her|him|have|has|had|any|some|tell|please|show|give|know|want|like|get|s|total|much|id|id is|same|else|department|dept|one|ones|first|good|nice|when)\b/g;
const CUE = /^(and|what about|how about|what of|then|so|ok|okay|also|for)\b|\b(also|too|as well)$/;
// Questions of their own even in the middle of another topic: the college
// office, and companies that recruit rather than partner a department.
const OWN = /\b(the|your|main) office\b|^office\b/;
const CLOCK = /\btime (is it|now)\b|\b(the|current) time\b/;

const DEPT_WORD = {
  CE: 'civil', CSE: 'cse', AIDS: 'ai department', ECE: 'ece', EEE: 'eee', EBE: 'biomedical',
  ME: 'mechanical', 'R&A': 'robotics', MBA: 'mba', MCA: 'mca', BSH: 'basic science',
};

const inDept = {
  hod: (d) => `who is the hod of ${d}`,
  seats: (d) => `how many seats in ${d}`,
  labs: (d) => `labs in ${d}`,
  achievements: (d) => `achievements of ${d}`,
  projects: (d) => `student projects of ${d}`,
  clubs: (d) => `clubs in ${d}`,
  companies: (d) => `companies that work with ${d}`,
  started: (d) => `when was ${d.replace(/ department$/, '')} department started`,
  faculty: (d) => `how many teachers in ${d}`,
  fees: (d) => `${d} course fees`,
  admission: (d) => (/^(mba|mca)$/.test(d) ? `${d} admission` : `btech ${d} admission`),
  where: (d) => `where is ${d.replace(/ department$/, '')} department`,
  about: (d) => `tell me about ${d.replace(/ department$/, '')} department`,
  more: (d) => `achievements of ${d}`,
};
const QUESTIONS = {
  dept: inDept,
  mtech: {
    seats: () => 'which mtech courses', admission: () => 'mtech admission', fees: () => 'mtech course fees', about: () => 'which mtech courses',
  },
  library: {
    time: () => 'library timing', where: () => 'where is the library', rules: () => 'library rules', food: () => 'library rules', more: () => 'digital library',
  },
  hostel: {
    warden: (h) => `${h} warden`, rules: (h) => `${h} rules`, food: (h) => `${h} food`, fees: (h) => `${h} fees`,
    admission: (h) => `${h} admission`, where: () => 'where is the hostel', about: (h) => h, contact: (h) => `${h} warden`,
    seats: (h) => h, more: () => 'hostel facilities',
  },
  canteen: { time: () => 'canteen timing', food: () => 'canteen food', where: () => 'where is the canteen' },
  bank: { time: () => 'bank timing', where: () => 'where is the bank' },
  gym: { where: () => 'where is the gym', time: () => 'gym timings' },
  placement: {
    companies: () => 'which companies come for placement', package: () => 'highest package in placement',
    contact: () => 'placement contact number', where: () => 'where is the placement cell', hod: () => 'who is the placement head',
  },
  bus: { fees: () => 'bus fees', time: () => 'bus timings' },
  principal: { contact: () => 'principal phone number', where: () => 'where is the principal office', about: () => 'who is the principal' },
  person: { department: (name) => `who is ${name}`, contact: () => 'how to meet a teacher', where: () => 'how to meet a teacher', about: (name) => `who is ${name}` },
  fest: { time: (name) => `when is ${name}`, about: (name) => `what is ${name}` },
};
// Words that, on their own, point at these subjects.
const PLACES = [
  ['library', /\blibrary\b/], ['canteen', /\bcanteen\b/], ['bank', /\b(bank|atm)\b/], ['gym', /\bgym\b/],
  ['placement', /\bplacements?\b/], ['bus', /\bbus(es)?\b/], ['principal', /\bprincipal\b/],
];

function subjectIn(q, findDepartments) {
  if (/\bhostels?\b/.test(q)) {
    const who = /\b(girls?|ladies|womens?)\b/.test(q) ? 'girls hostel' : /\b(boys?|gents|mens?)\b/.test(q) ? 'boys hostel' : 'hostel';
    return { type: 'hostel', name: who, words: /\b(hostels?|girls?|ladies|womens?|boys?|gents|mens?)\b/g };
  }
  const place = PLACES.find(([, re]) => re.test(q));
  if (place) return { type: place[0], name: place[0], words: new RegExp(place[1].source, 'g') };
  const fest = FESTS.find((f) => f.match.test(q));
  if (fest) return { type: 'fest', name: fest.name.toLowerCase(), words: new RegExp(fest.match.source, 'g') };
  if (/\bmtech\b/.test(q)) return { type: 'mtech', name: 'mtech', words: /\bmtech\b/g };
  const depts = findDepartments(q.replace(/\bai\b(?! (&|and|department))/, 'ai department'));
  if (depts.length !== 1) return null;
  const name = depts[0].key === 'AIDS' && /\bdata science\b/.test(q) && !/\b(ai|artificial)\b/.test(q) ? 'data science' : DEPT_WORD[depts[0].key];
  return { type: 'dept', name, dept: true };
}

const aspectIn = (q) => ASPECTS.find(([, re]) => re.test(q))?.[0] || null;

// True when nothing is left but the aspect and small words: "how many seats
// are there" is a follow-up, "how many seats in the bus" is its own question.
function onlyAspect(q, aspect) {
  const re = ASPECTS.find(([id]) => id === aspect)[1];
  return !q.replace(/[?.!,']+/g, ' ').replace(new RegExp(re.source, 'g'), ' ').replace(FILLER, ' ').trim();
}

const write = (subject, aspect) => QUESTIONS[subject.type]?.[aspect]?.(subject.name) || null;

// The follow-up as a full question, or null when it needs no help.
export function inFull(q, ctx, findDepartments) {
  const { subject, aspect: lastAspect } = ctx || {};
  // "brahma 2024" is complete; "what about 2023?" after it is not.
  const year = /\b20\d\d\b/.exec(q)?.[0];
  if (year && /\b(brahma|ashwamedha)\b/.test(q)) return null;
  if (year && /^(brahma|ashwamedha)$/.test(subject?.name) && q.split(/\s+/).length <= 5) return `${subject.name} ${year}`;
  // "where is this lab", "directions to these labs" (heard as "lambs").
  if (/\b(where|directions?|location|way|how (do|can|to)|evide)\b/.test(q) && /\b(labs?|lambs?|lamps?|laps?)\b/.test(q) && !/\bfab\b/.test(q)) {
    if (subjectIn(q, findDepartments)) return null;
    if (subject?.type === 'dept' && /\b(this|these|that|those|the|it|its|lambs?|lamps?)\b/.test(q)) return `where is the ${subject.name} lab`;
    return 'where is the lab';
  }
  if (CLOCK.test(q) || OWN.test(q) || q.split(/\s+/).length > 9) return null;
  const aspect = aspectIn(q);

  // "and for boys?" after a hostel question.
  if (subject?.type === 'hostel' && /\b(boys?|girls?|ladies|gents)\b/.test(q) && !/\bhostel\b/.test(q)) {
    const name = /\b(boys?|gents)\b/.test(q) ? 'boys hostel' : 'girls hostel';
    return write({ type: 'hostel', name }, aspect || lastAspect || 'about');
  }
  // "what about Kothamangalam?" after a bus question.
  if (subject?.type === 'bus' && placeAsked(q) && !/\bbus\b/.test(q) && (CUE.test(q) || q.split(/\s+/).length <= 3 || /^i(('| a)?m| am| live| stay| come)\b/.test(q))) {
    return `bus from ${placeAsked(q).toLowerCase()}`;
  }
  const named = subjectIn(q, findDepartments);
  if (named) {
    if (aspect || (!CUE.test(q) && q.split(/\s+/).length > 3)) return null;
    const alone = named.dept && q.split(/\s+/).length <= 2; // just "CSE"
    return (lastAspect && write(named, lastAspect)) || (alone ? write(named, 'about') : null);
  }
  if (!subject || !aspect || !onlyAspect(q, aspect)) return null;
  if (subject.type === 'dept' && aspect === 'companies' && /\b(come|came|visited|recruit\w*)\b/.test(q)) return null;
  return write(subject, aspect);
}

// What to remember after `q` (already in full) was answered by `rule`.
export function remember(q, rule, reply, findDepartments) {
  if (rule === 'person') {
    const names = [...reply.matchAll(/([A-Z][^.]*?(?:\. ?[A-Z][^.]*?)*) is /g)];
    return { subject: names.length === 1 ? { type: 'person', name: names[0][1].toLowerCase() } : null, aspect: 'about' };
  }
  const found = subjectIn(q, findDepartments);
  const subject = found && { type: found.type, name: found.name };
  // These rules also answer without the word being said.
  const known = { hod: 'hod', 'course-admission': 'admission' }[rule];
  return { subject, aspect: known || aspectIn(q) || 'about' };
}
