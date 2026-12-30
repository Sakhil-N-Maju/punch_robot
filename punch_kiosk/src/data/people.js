// "Who is ...?" answered from the college's own lists. Speech recognition
// spells names its own way ("Sharika" for "Sarika"), so names are compared by
// sound. Every part of the name heard must be on the list: a near miss is not
// answered with somebody else.
import { facultyDirectory, leadership } from './asietContent.js';

const TITLES = /\b(dr|prof|professor|mr|mrs|ms|sri|smt|sir|maam|madam|miss|teacher|guys)\b/g;
const NOT_A_NAME = /\b(the|a|an|of|in|at|our|your|my|this|that|these|those|for|to|is|are|was|and|or|who|what|he|she|they|it|there|here|college|campus|department|principal|hod|head|charge|president|minister|chief|ceo|chairman|founder|director|inventor|author|best)\b/;

// Both spellings of one sound must give the same key.
function soundKey(word) {
  return word
    .replace(/sh/g, 's').replace(/th/g, 't').replace(/ph/g, 'f')
    .replace(/ee/g, 'i').replace(/oo/g, 'u').replace(/w/g, 'v')
    .replace(/(.)\1+/g, '$1');
}

function parts(name) {
  const words = name.toLowerCase().replace(/[^a-z]+/g, ' ').replace(TITLES, ' ').split(' ').filter(Boolean);
  return {
    names: words.filter((w) => w.length > 2).map(soundKey),
    initials: words.filter((w) => w.length <= 2).join(''),
  };
}

const PEOPLE = [
  ...leadership.map((p) => ({ name: p.name, about: `our ${p.role}` })),
  // A leader who also teaches is described once, by the leadership post.
  ...facultyDirectory.flatMap((d) => d.members
    .filter((m) => !leadership.some((l) => l.name === m.name))
    .map((m) => ({
      name: m.name,
      about: `${m.designation.replace(/ \(.*\)/, '')} in our ${d.name} department`,
    }))),
].map((p) => ({ ...p, ...parts(p.name) }));

// The recogniser also swaps k/g and t/d ("Shariga"). That is only offered as a
// suggestion, since both spellings can be real names.
const loose = (key) => key.replace(/g/g, 'k').replace(/d/g, 't');

function findPeople(spoken, sound = (key) => key) {
  const asked = parts(spoken);
  if (!asked.names.length) return [];
  return PEOPLE.filter((p) => asked.names.every((n) => p.names.map(sound).includes(sound(n)))
    && [...asked.initials].every((i) => p.initials.includes(i)));
}

const describe = (found) => found.map((p) => `${p.name} is ${p.about}.`).join(' ');

const LEAD_IN = '^(?:(?:so|and|then|ok|okay|now)[\\s,]+)*';
// Asking for a member of staff: an unknown name gets "not on the list".
const STAFF_ASK = [
  new RegExp(`${LEAD_IN}(?:(?:can|could|may) i (?:know|ask) (?:about )?|do you (?:know|have) |tell me about |(?:is|are) there )?(?:a |any )?(?:faculty(?: member)?|professor|teacher|staff(?: member)?|someone|anyone|somebody)\\s+(?:named|called|by the name(?: of)?)\\s+(.+)$`),
  new RegExp(`${LEAD_IN}(?:who is|who's|tell me about)\\s+((?:dr|prof|professor)\\b\\.?.+)$`),
];
// "Who is X": only answered when X is on the list, otherwise it is left to
// the general path (the visitor may mean anyone in the world).
const ANY_ASK = [
  new RegExp(`${LEAD_IN}(?:who is|who's)\\s+(.+)$`),
  /^(.+?)[\s,]+who(?: is|'s)? (?:he|she)(?: is)?$/,
];

const NOT_LISTED = "I couldn't find anyone by that name in our faculty list. Please check the spelling, or ask at the reception desk.";

function cleaned(query) {
  return query.replace(/[?!]+/g, '').replace(/\.+$/, '').trim();
}

function answerFor(found) {
  if (found.length > 3) return 'Several people here have that name. Please say the full name, or look under Academics & Programs on the home screen.';
  return describe(found);
}

export function personReply(query) {
  const q = cleaned(query);
  for (const [patterns, strict] of [[STAFF_ASK, true], [ANY_ASK, false]]) {
    for (const re of patterns) {
      const spoken = re.exec(q)?.[1];
      if (!spoken) continue;
      const name = spoken.replace(TITLES, ' ').trim();
      if (!name || name.split(/\s+/).length > 4 || NOT_A_NAME.test(name)) continue;
      const found = findPeople(name);
      if (found.length) return answerFor(found);
      if (!strict) return null;
      const near = findPeople(name, loose);
      return near.length && near.length <= 3
        ? `I don't have that exact name. Did you mean ${describe(near)}`
        : NOT_LISTED;
    }
  }
  // A name said on its own, as people do after "I couldn't find that".
  const bare = q.replace(TITLES, ' ').replace(/\s+/g, ' ').trim();
  if (bare && bare.split(' ').length <= 4 && !NOT_A_NAME.test(bare)) {
    const found = findPeople(bare);
    if (found.length) return answerFor(found);
  }
  return null;
}
