// Does Punch know every word of a question? A word that is neither ordinary
// English nor one of the college's own was misheard, and a small model makes
// up a meaning for it ("radi shankara" became an actor). Such a question never
// reaches the model: it is offered back repaired, or asked again.
import { COMMON_WORDS } from './commonWords.js';
import * as content from './asietContent.js';
import { FESTS, PLACE_NAMES } from './vocabulary.js';
import { distance, sound } from './whereAsked.js';

const COMMON = new Set(COMMON_WORDS.split(' '));

// Rare in everyday English, but a fair thing to ask a robot at a tech college.
const FAIR = new Set(('kubernetes tensorflow pytorch keras overfitting underfitting backpropagation quicksort mergesort heapsort bubblesort vlsi chatgpt openai '
  + 'chatbot chatbots webdev devops jupyter numpy pandas matplotlib opencv raspberrypi microcontroller microcontrollers mosfet opamp verilog vhdl matlab autocad '
  + 'solidworks plc scada lidar slam ros ubuntu postgres mongodb nodejs javascript typescript kotlin golang fullstack frontend backend '
  + 'onam vishu kathakali theyyam mohiniyattam kalaripayattu sadya ramayana ramayanam mahabharata mahabharatham bhagavad gita upanishads thiruvathira pookalam '
  + 'kalam apj tagore ambedkar ezhuthachan vyasa valmiki isro drdo neet jee mbbs bds upsc psc sslc ktu keam kmat cmat lbs naac nba kirf nirf aicte ugc '
  + 'btech mtech mba mca bca bba bcom bsc phd cse ece eee ebe hod nri iedc tbi atm wifi gpa cgpa sgpa asiet adi shankara shankaracharya advaita manglish '
  + 'thiruvananthapuram kozhikode').split(' '));

// Every word in the college's own content: staff, labs, clubs, events, places.
const OURS = new Set();
const collect = (value) => {
  if (typeof value === 'string') {
    if (!/^\/assets|^https?:|@/.test(value)) value.toLowerCase().split(/[^a-z]+/).forEach((w) => { if (w.length >= 3) OURS.add(w); });
  } else if (value && typeof value === 'object') Object.values(value).forEach(collect);
};
Object.values(content).forEach(collect);
[...PLACE_NAMES, ...FESTS.map((f) => f.name)].forEach(collect);
// Names a repair may turn a strange word into.
const TARGETS = [...OURS].filter((w) => w.length >= 5 && !COMMON.has(w)).map((word) => ({ word, code: sound(word) }));

const known = (w) => w.length < 3 || COMMON.has(w) || OURS.has(w) || FAIR.has(w)
  || (w.endsWith('s') && (COMMON.has(w.slice(0, -1)) || OURS.has(w.slice(0, -1)) || FAIR.has(w.slice(0, -1))));

export const strangeWords = (query) => query.toLowerCase().replace(/'s\b|'/g, '').split(/[^a-z]+/).filter((w) => !known(w));

// "radi shankara", "ready shankar", "hadi sangara": the college's name with its
// first word misheard. Ravi Shankar and others by that name are somebody else.
const NAME = /\b(?:([a-z]+) )?(sh?[ae]n[gk]h?[ae]r(?:a|an|ah|as|am)?)\b(?! ?(?:charya|acharya|mahadevan|nag|dayal|jaikishan))/;
const SOMEBODY = /^(ravi|uday|udaya|gauri|gowri|siva|shiva|bhavani|hari|uma|prem|tara|mani|sri|sree|jay|jai|lord|god|guru|pandit)$/;
const LEADS = /^(i|a|an|the|to|in|at|of|is|does|do|did|has|have|about|choose|join|like|why|what|how|and|for|from|with|your|our|this|study|visit|reach|you|me|we)$/;
function repairName(query) {
  return query.replace(NAME, (all, first, last) => {
    if (first === 'adi' || (first && SOMEBODY.test(first))) return all;
    return first && LEADS.test(first) ? `${first} adi shankara` : 'adi shankara';
  });
}

function nearest(word) {
  const code = sound(word);
  const scored = TARGETS.map((t) => ({
    word: t.word,
    near: Math.max(1 - distance(word, t.word) / Math.max(word.length, t.word.length),
      code.length >= 5 ? 0.95 * (1 - distance(code, t.code) / Math.max(code.length, t.code.length)) : 0),
  })).sort((a, b) => b.near - a.near);
  return scored[0]?.near >= 0.75 ? scored[0].word : null;
}

// The question with its strange words replaced by the college's nearest ones,
// or null when there is nothing to repair.
export function repaired(query) {
  let out = repairName(query);
  for (const word of strangeWords(out)) {
    const better = word.length >= 5 && nearest(word);
    if (better) out = out.replace(new RegExp(`\\b${word}\\b`, 'g'), better);
  }
  return out === query ? null : out;
}

const CAPITALS = /\b(hod|cse|ece|eee|ebe|ai|mba|mca|ktu|naac|nba|iedc|tbi|asiet|atm|nri|keam|ieee|nss)\b/g;
// As a visitor would like to read it on a button.
export function asQuestion(query) {
  const text = query.replace(/[?.!\s]+$/, '').replace(/\badi shankara\b/g, 'Adi Shankara').replace(CAPITALS, (w) => w.toUpperCase())
    .replace(/\bbtech\b/g, 'B.Tech').replace(/\bmtech\b/g, 'M.Tech').replace(/\bi\b/g, 'I');
  return `${text[0].toUpperCase()}${text.slice(1)}${/^(tell|give|show|explain|i) /i.test(text) ? '' : '?'}`;
}
