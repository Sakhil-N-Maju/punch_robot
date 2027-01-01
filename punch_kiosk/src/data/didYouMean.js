// "Did you mean ...?" for a question nothing could answer, because a word was
// misheard or misspelled. The visitor's words are compared, by sound and by
// spelling, with questions Punch is known to answer (tests/chatEngine.test.mjs
// checks every one). Nothing is assumed: the visitor picks.
import { strangeWords } from './knownWords.js';
import { distance, sound } from './whereAsked.js';

const isStrange = (word) => strangeWords(word).length > 0;

const DEPARTMENTS = ['Civil', 'CSE', 'AI', 'Data Science', 'ECE', 'EEE', 'Biomedical', 'Mechanical', 'Robotics', 'MBA', 'MCA'];
const WITH_LABS = DEPARTMENTS.filter((d) => !['Data Science', 'MBA'].includes(d));

const QUESTIONS = [
  ...DEPARTMENTS.map((d) => `Who is the HOD of ${d}?`),
  ...DEPARTMENTS.map((d) => `How many seats are there in ${d}?`),
  ...WITH_LABS.map((d) => `What labs are there in ${d}?`),
  ...DEPARTMENTS.filter((d) => d !== 'Data Science').map((d) => `Tell me about the ${d} department`),
  'How do I apply for admission?', 'How do I get admission?', 'How do I join B.Tech?', 'How do I join M.Tech?', 'How do I join MBA?', 'How do I join MCA?',
  'How do I apply for a PhD?', 'What is the last date for admission?', 'What documents are needed for admission?',
  'How does NRI quota admission work?', 'How does management quota admission work?', 'Is KEAM compulsory?', 'Is GATE required for M.Tech?',
  'What courses do you offer?', 'What is the admission phone number?', 'What are the fees?', 'What scholarships are available?',
  'Where is the canteen?', 'What are the canteen timings?', 'What food is available in the canteen?',
  'Where is the library?', 'What are the library timings?', 'What are the library rules?', 'How many books can I borrow?',
  'Tell me about the hostel', 'Tell me about the girls hostel', 'Tell me about the boys hostel', 'Who is the hostel warden?', 'What are the hostel rules?', 'What are the hostel timings?',
  'Where are the college buses?', 'What are the bus timings?', 'Is there a bus from Aluva?', 'Is there a bus from Kothamangalam?',
  'Where is the principal office?', 'Who is the principal?', 'What is the principal phone number?',
  'Where is the placement cell?', 'Tell me about placements', 'Which companies come for placement?', 'What is the highest package?',
  'Where is the exam cell?', 'When are the exams?', 'Where is the washroom?', 'Where is the auditorium?', 'Where is the seminar hall?',
  'Where is the college office?', 'Where is the parking?', 'Where is the reception?', 'Where is the gym?', 'Where is the college store?',
  'Is there an ATM?', 'What are the bank timings?', 'Is there Wi-Fi?', 'Is there a wellness clinic?', 'What sports facilities are there?',
  'What are the college timings?', 'What is the college phone number?', 'What is the college address?', 'What is the college website?',
  'How do I reach the college?', 'Which is the nearest railway station?', 'Is the college open on Saturday?',
  "What's the next college event?", 'What is Brahma?', 'What is Ashwamedha?', 'What is Prayag?',
  'What clubs are there?', 'Tell me about IEEE', 'Tell me about NSS', 'What is TinkerHub?', 'What is IEDC?', 'Tell me about the Fab Lab',
  'What is the NAAC grade?', 'Which courses are NBA accredited?', 'What is the college ranking?', 'When was the college founded?',
  'Which university is the college under?', 'Tell me about this college', 'Why should I choose this college?', 'Who is the CEO?', 'Who is the managing trustee?',
  'How do I give a complaint?', 'I want to report ragging', 'Is there an internship?', 'How do I get a certificate?', 'I lost my bag',
  'Who was Adi Shankaracharya?',
];

// Short words sound like too many others to compare letter by letter. These
// are the ones a recogniser writes for them; the visitor is asked, never told.
const HEARD_AS = {
  hod: ['hot', 'hood', 'hoed', 'hud', 'hard', 'hoard', 'hold', 'odd', 'hodgy', 'hawd', 'head', 'h2o', 'huge', 'hog'],
  fees: ['fish', 'fis', 'peas', 'piece', 'peace', 'phase', 'face', 'feast', 'fee', 'feed', 'feet', 'fries'],
  bus: ['bass', 'boss', 'buzz', 'best', 'pass', 'bust', 'us', 'bath'],
  buses: ['basis', 'bosses', 'busses', 'passes'],
  labs: ['laps', 'lambs', 'lamps', 'lads', 'lapse', 'lips', 'loves'], lab: ['lap', 'lamb', 'lamp', 'love', 'lad'],
  seats: ['sheets', 'seeds', 'sits', 'seat', 'sweets', 'cits', 'sheet'],
  clubs: ['clap', 'claps', 'clubbed', 'globs', 'plaps'],
  warden: ['garden', 'burden', 'wooden', 'wartime', 'word'],
  canteen: ['candy', 'canton', 'content', 'contain', 'cantina', 'kenting', 'cotton'],
  placement: ['basement', 'replacement', 'pavement', 'payment', 'statement'],
  placements: ['basements', 'replacements', 'pavements', 'payments'],
  admission: ['omission', 'emission', 'addition', 'edition', 'mission', 'permission', 'ammunition'],
  principal: ['principle', 'prince', 'principals'], exams: ['example', 'examples', 'exam', 'zams', 'yams'],
  exam: ['example', 'zam', 'yam'], hostel: ['hostile', 'hotel', 'hustle', 'apostle', 'pistol'],
  timings: ['dining', 'tidings', 'timing', 'time', 'mining', 'times'],
  ece: ['easy', 'ec', 'esi', 'icy', 'ac', 'easier', 'eec', 'easye'], eee: ['triple', 'ee', 'eeg', 'three'],
  cse: ['csc', 'cs', 'cac', 'see', 'sea', 'css', 'cc', 'cst'], ai: ['eye', 'aye', 'hey', 'a1', 'ei'],
  mba: ['nba', 'embassy', 'mpa', 'nbaa'], mca: ['mcat', 'mc', 'nca', 'mka'], civil: ['simple', 'cable', 'several', 'sibyl', 'saville'],
  mtech: ['attack', 'mtec', 'match', 'mctech', 'empty'], btech: ['bteck', 'beat', 'beach', 'betty', 'pitch', 'bitec'],
  keam: ['cream', 'team', 'game', 'came', 'kim', 'scheme', 'chem'], gate: ['get', 'great', 'cade'],
  naac: ['knack', 'neck', 'snack', 'nack', 'knock', 'nac'], gym: ['jim', 'jam', 'gem', 'gin', 'chim'],
  atm: ['80m', 'item', 'atom'], wi: ['wife', 'vi', 'why'], nss: ['ness', 'ns', 'nsss'], ieee: ['triple', 'eye'],
  event: ['even', 'vent', 'avent'], rules: ['ruse', 'roots', 'roles', 'rolls', 'ruled', 'loose'], book: ['buck', 'brook'],
  aluva: ['lover', 'allure', 'hello', 'lua', 'loha', 'alover'],
  library: ['liberty', 'delivery', 'livery', 'literary'], washroom: ['mushroom', 'washrooms', 'vashram', 'warrum'],
  courses: ['cause', 'causes', 'horses', 'curses', 'coarse', 'cars'], parking: ['barking', 'packing', 'backing', 'marking'],
  office: ['officer', 'of', 'offers', 'orifice'], complaint: ['compliant', 'complain', 'complained'],
  package: ['baggage', 'packet', 'backage', 'packages'], scholarships: ['scholarship', 'scholars'], robotics: ['aerobics', 'robotic'],
  mechanical: ['medical', 'chemical', 'mechanic', 'mechanics'], biomedical: ['medical', 'bio', 'biomedic'],
  reception: ['perception', 'deception', 'inception', 'receptions'], auditorium: ['auditory', 'odditorium', 'editorial'],
};

const FILLER = new Set(('a an the is are was were am be do does did can could will would should i we you me my your our it its this that these there here '
  + 'of for in at on to from with by and or so ok okay please tell know want like need get give show say about what whats which who whos whose how many much '
  + 'when where why has have had any some one also just say sir madam hello hi hey punch available come work under details detail process procedure structure information info college campus asiet department dept near').split(' '));

// "When does it open" asks for the timings.
const SAME = { open: 'timings', opens: 'timings', opening: 'timings', close: 'timings', closes: 'timings', closing: 'timings', hours: 'timings' };
const wordsOf = (text) => text.toLowerCase().replace(/b\.tech/g, 'btech').replace(/m\.tech/g, 'mtech').replace(/wi-fi/g, 'wifi').replace(/[^a-z0-9 ]+/g, ' ')
  .split(' ').filter((w) => w && !FILLER.has(w)).map((w) => SAME[w] || w);
// What sort of question it is counts a little: "where" against "when".
const kindOf = (text) => /\b(where|when|who|how many|how|which|what|is|tell)\b/.exec(text.toLowerCase())?.[1];

// A question made only of small words ("where are the college buses") still
// needs something to hold on to, so each keeps at least its own key words.
const CATALOGUE = QUESTIONS.map((label) => ({ label, words: [...new Set(wordsOf(label))], kind: kindOf(label) }));

// Near in sound, but words in their own right.
const DIFFERENT = new Set(['robots/robotics', 'story/store', 'robot/robotics', 'company/complaint', 'song/ranking', 'founder/founded', 'manage/management']);

function alike(heard, meant) {
  if (heard === meant) return 1;
  if (DIFFERENT.has(`${heard}/${meant}`)) return 0;
  if (HEARD_AS[meant]?.includes(heard)) return 0.85;
  if (heard.length < 4 || meant.length < 4) return 0;
  const a = sound(heard); const b = sound(meant);
  const bySound = Math.min(a.length, b.length) >= 4 ? 1 - distance(a, b) / Math.max(a.length, b.length) : 0;
  const bySpelling = 1 - distance(heard, meant) / Math.max(heard.length, meant.length);
  const best = Math.max(bySound * 0.95, bySpelling);
  // An everyday word ("story") was probably heard right; a strange one was not.
  return best >= (isStrange(heard) ? 0.66 : 0.84) ? Math.min(best, 0.95) : 0;
}

function score(heard, pairs, item, kind) {
  if (!item.words.length) return { value: 0 };
  const best = (word) => Math.max(0, ...heard.map((h) => alike(h, word)), ...pairs.map((p) => alike(p, word)));
  const found = item.words.map(best);
  const recall = found.reduce((a, b) => a + b, 0) / found.length;
  const precision = heard.reduce((sum, h, i) => sum + Math.max(
    ...item.words.map((w) => alike(h, w)),
    ...[pairs[i - 1], pairs[i]].filter(Boolean).flatMap((p) => item.words.map((w) => alike(p, w))),
  ), 0) / heard.length;
  if (!recall || !precision) return { value: 0 };
  const value = (2 * recall * precision) / (recall + precision);
  return { value: value + (kind && kind === item.kind ? 0.03 : 0), precision, repaired: found.some((f) => f > 0 && f < 1) };
}

/**
 * Up to two questions the visitor may have meant.
 *   sure = true   only when a word was clearly misheard and the rest fits, so
 *                 that an ordinary general question still goes to the model
 *   sure = false  the nearest ones, for when the model had no answer either
 */
export function didYouMean(query, { sure = true } = {}) {
  const heard = wordsOf(query);
  if (!heard.length || heard.length > 8) return [];
  const pairs = heard.slice(0, -1).map((w, i) => w + heard[i + 1]);
  const kind = kindOf(query);
  const ranked = CATALOGUE.map((item) => ({ label: item.label, kind: item.kind, ...score(heard, pairs, item, kind) }))
    .sort((a, b) => b.value - a.value);
  const top = ranked[0];
  // A word left over ("the CEO of Google") means another question altogether.
  if (!sure && top.precision < 0.62) return [];
  // "What is candy" is a fair question; only "What is Brahma" is a near miss for it.
  if (sure && /^what (is|are|was) (an? |the )?\w+\W*$/.test(query) && top.kind !== 'what') return [];
  if (top.value < (sure ? 0.8 : 0.6) || (sure && !top.repaired)) return [];
  return ranked.filter((r, i) => i < 2 && r.value >= top.value * 0.87 && r.value >= (sure ? 0.64 : 0.5)).map((r) => r.label);
}

export function askWhich(options) {
  return options.length === 1
    ? `Sorry, I may have misheard. Did you mean "${options[0]}"`
    : `Sorry, I may have misheard. Did you mean "${options[0]}" or "${options[1]}"`;
}

// The visitor's reply to askWhich(): an option, 'none', or null for a new question.
export function chosen(query, options) {
  if (!options?.length) return null;
  const q = query.toLowerCase().replace(/[.,!?]+/g, ' ').replace(/\s+/g, ' ').trim();
  if (/^(no|nope|none|neither|none of (these|them)|not (that|those|these)|no no)( thanks?| thank you)?$/.test(q)) return 'none';
  if (/^(the )?(second|2nd|two|2|last|latter|option (two|2)|number (two|2)|second one|last one)( one| option| question)?( please)?$/.test(q)) return options[1] || options[0];
  if (/^(yes|yeah|yep|ya|sure|correct|right|exactly|ok|okay|yes please|(the )?(first|1st|one|1|former|option (one|1)|number (one|1))( one| option| question)?|that('s| is) (it|right|correct)|yes (that|the first)( one)?)( please)?$/.test(q)) return options[0];
  return null;
}

export const OFFERED_QUESTIONS = QUESTIONS;
