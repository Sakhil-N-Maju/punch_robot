import { placeAsked } from './vocabulary.js';

// Every way of asking for a place, turned into "where is the <place>", and a
// misheard place name repaired by its sound ("where is the candy" -> canteen).
// The rules in chatEngine.js then answer the one wording.

// Places a visitor asks for, as they would say them. Whether the map has the
// place or not is for the rules to know (places.js, detailRules.js).
const NAMES = [
  'canteen', 'cafeteria', 'library', 'hostel', 'girls hostel', 'ladies hostel', 'boys hostel',
  'principal office', 'principal room', 'principal cabin', 'placement cell', 'placement office',
  'office', 'college office', 'admission office', 'administrative office', 'exam cell', 'washroom', 'toilet', 'bathroom',
  'restroom', 'ladies toilet', 'ladies washroom', 'gents toilet', 'auditorium', 'seminar hall',
  'mini seminar hall', 'college store', 'store', 'stationery', 'it centre', 'wellness clinic', 'clinic', 'gym', 'fab lab',
  'bank', 'atm', 'parking', 'reception', 'main gate', 'gate', 'ground', 'playground', 'mba block', 'civil block',
  'mechanical block', 'ai block', 'ccf block', 'arise lab', 'mba library', 'mca library', 'lift', 'staff room',
  'ai department', 'cse department', 'ece department', 'eee department', 'civil department',
  'mechanical department', 'mca department', 'mba department', 'robotics department', 'biomedical department',
  'computer science department', 'electronics department', 'electrical department',
];
const LAB_NAMES = ['ai', 'data science', 'cse', 'computer science', 'computer', 'ece', 'electronics', 'eee', 'electrical', 'mechanical', 'civil', 'robotics',
  'biomedical', 'mca', 'turing', 'hinton', 'hamilton', 'si', 'internet', 'vlsi', 'vlsi design', 'microprocessor', 'microcontroller', 'iot', 'circuit',
  'project', 'simulation', 'cnc', 'machine tools', 'fluid mechanics', 'thermal', 'geotechnical', 'survey', 'material testing', 'transportation',
  'environmental', 'geology', 'advanced programming', 'physics', 'chemistry', 'networking', 'programming'];
const KNOWN = new Set([...NAMES, 'lab', 'labs', ...LAB_NAMES.flatMap((n) => [`${n} lab`, `${n} labs`, `${n} department lab`, `${n} department labs`])]);

// Each pattern leaves the place in the first group.
const ASKS = [
  // "there is the canteen" is how "where is the canteen" gets heard.
  /^(?:where|were|wear|ware|there|their|vere|when)(?:'?s| is| are)? (?:the |your |our |a |an |my )?(.+)$/,
  /^(?:can|could|will) you (?:please )?(?:tell|show) me (?:where |the way to )?(?:is |are )?(?:the |your )?(.+?)(?: is| are)?$/,
  /^(?:please )?(?:tell|show) me (?:where |the way to )?(?:is |are )?(?:the |your )?(.+?)(?: is| are)?$/,
  /^(?:please )?(?:take|bring|guide|lead) me to (?:the |your )?(.+)$/,
  /^(?:i (?:want|need|have|would like|wish) to|i wanna|let me|how (?:do|can|should) (?:i|we)|how to) (?:go|get|reach|find|visit|see|come)(?: to)? (?:the |your )?(.+)$/,
  /^(?:where|how) can i (?:find|see) (?:the |your |a )?(.+)$/,
  /^(?:which|what) (?:floor|block|building) (?:is|has) (?:the |your )?(.+?)(?: in| on)?$/,
  /^(?:(?:could|can|will) you |please )?(?:give|tell|show) me (?:the )?(?:directions?|way|route|location) (?:to|of|for) (?:the )?(?:location of )?(?:the |your |these |this )?(.+)$/,
  /^(?:the )?(?:location|way|directions?|route) (?:of|to|for) (?:the |your )?(.+)$/,
  /^(?:i am |i'm |im )?(?:looking|searching) for (?:the |your )?(.+)$/,
  /^(?:the )?(.+?) (?:where|location|evide|evideya|evideyanu|where is it)$/,
];
const TAIL = /(?: (?:is|are|located|situated|please|here|now|at|punch|in (?:this|the|your) (?:college|campus)|on (?:the )?campus))+$/;

const clean = (q) => q.replace(/[?!.,]+/g, ' ').replace(/\bprincipal'?s\b/g, 'principal').replace(/\b(ladies|girls|boys|gents)'/g, '$1')
  .replace(/\b(ai|cse|ece|eee) and ds\b/g, '$1').replace(/\blaborator(y|ies)\b/g, 'lab').replace(/\bcenter\b/g, 'centre').replace(/\s+/g, ' ').trim();

// The place part of a "where" question, or null.
function placePart(q) {
  for (const ask of ASKS) {
    const found = ask.exec(q)?.[1]?.replace(TAIL, '').trim();
    if (found) return found;
  }
  return null;
}

// Letters that recognisers swap get one code; vowels only mark a syllable.
const CODES = { b: 'p', p: 'p', f: 'f', v: 'f', w: 'f', c: 'k', k: 'k', g: 'k', q: 'k', x: 'k', j: 's', s: 's', z: 's', d: 't', t: 't', l: 'l', r: 'r', m: 'n', n: 'n', h: '' };
export const sound = (text) => text.replace(/[^a-z]/g, '').replace(/ph/g, 'f').replace(/c(?=[eiy])/g, 's')
  .replace(/[aeiouy]+/g, 'A').replace(/[a-z]/g, (c) => CODES[c] ?? '').replace(/(.)\1+/g, '$1');

export function distance(a, b) {
  let row = Array.from({ length: b.length + 1 }, (_, i) => i);
  for (let i = 1; i <= a.length; i += 1) {
    const next = [i];
    for (let j = 1; j <= b.length; j += 1) {
      next[j] = Math.min(row[j] + 1, next[j - 1] + 1, row[j - 1] + (a[i - 1] === b[j - 1] ? 0 : 1));
    }
    row = next;
  }
  return row[b.length];
}

const SOUNDS = NAMES.map((name) => ({ name, code: sound(name) }));
// Real words and places that only sound near one of ours.
const NOT_MISHEARD = /\b(hospital|hotel|airport|station|temple|church|mosque|market|garden|kitchen|kolkata|kerala|india|police|post|school|country|capital|city|town|sun|moon)\b/;

function soundsLike(part) {
  if (NOT_MISHEARD.test(part) || placeAsked(part) || part.split(' ').length > 3) return null;
  const code = sound(part);
  if (code.length < 5) return null; // too short to tell apart
  const near = SOUNDS
    .map(({ name, code: c }) => ({ name, off: distance(code, c) / Math.max(code.length, c.length), same: code[0] === c[0] }))
    .filter((n) => n.same && n.off <= 0.25)
    .sort((a, b) => a.off - b.off);
  // Two different places equally near: better to ask than to pick one.
  if (!near.length || (near[1] && near[1].off === near[0].off)) return null;
  return near[0].name;
}

// "there is the canteen" -> "where is the canteen". Null when it is not a
// question about one of our places.
export function asWhere(query) {
  const part = placePart(clean(query));
  if (!part) return null;
  // "exam sell" is the exam cell letter for letter in sound.
  const same = KNOWN.has(part) ? part : part.length >= 6 && SOUNDS.find(({ code }) => code.length >= 6 && code === sound(part))?.name;
  return same ? `where is the ${same}` : null;
}

// For a "where" question nothing could answer: { place, query } or null.
export function misheardPlace(query) {
  const part = placePart(clean(query));
  const place = part && !KNOWN.has(part) ? soundsLike(part) : null;
  return place && { place, query: `where is the ${place}` };
}
