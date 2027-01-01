// Words the college and the visitors use that a general recogniser and a small
// model do not know: our fests, and places in Kerala. Used to repair what was
// heard and to answer from facts. Add a word here, with a test, when a real
// visitor's question shows it is needed.

// Sources: asietContent.js, and www.adishankara.ac.in news for Advaiya (2022).
export const FESTS = [
  { match: /\bbrahma\b/, name: 'Brahma', about: 'our national techno-cultural festival, "Awaken the Creator Within", held since 2004. It runs for three days, with the Thyagaraja Aradhana, dance and music contests, a hackathon and a pro show' },
  { match: /\bashwamedha\b/, name: 'Ashwamedha', about: 'our annual technical festival, where students from across the country compete in coding, robotics and design' },
  { match: /\bprayag\b/, name: 'Prayag', about: 'the annual tech fest of our Artificial Intelligence and Data Science department' },
  { match: /\badvaiya\b/, name: 'Advaiya', about: 'our college arts fest' },
];

// Places on our college bus routes, each with its route as the website lists it.
export const BUS_ROUTES = {
  Amballoor: 'Amballoor via Pudukkad', Pudukkad: 'Amballoor via Pudukkad',
  Kothamangalam: 'Kothamangalam', Irinjalakuda: 'Irinjalakuda',
  Thuravoor: 'Thuravoor via Aroor', Aroor: 'Thuravoor via Aroor',
  Valanjambalam: 'Valanjambalam', 'Fort Kochi': 'Fort Kochi',
  Kodungallur: 'Kodungallur via Manjali', Manjali: 'Kodungallur via Manjali',
  Vazhikulangara: 'Vazhikulangara via Koonammavu', Koonammavu: 'Vazhikulangara via Koonammavu',
  Piravom: 'Piravom via Kolenchery', Kolenchery: 'Piravom via Kolenchery',
  Manjummel: 'Manjummel via Edayar', Edayar: 'Manjummel via Edayar',
  'High Court': 'High Court via Chittoor', Chittoor: 'High Court via Chittoor',
  Mala: 'Mala via Kurumassery', Kurumassery: 'Mala via Kurumassery',
  Kangarapady: 'Kangarapady', Ponjassery: 'Ponjassery-Aluva', Aluva: 'Ponjassery-Aluva',
  Thevara: 'Thevara via Vazhakkala', Vazhakkala: 'Thevara via Vazhakkala',
  Muvattupuzha: 'Muvattupuzha via Kuruppampady', Kuruppampady: 'Muvattupuzha via Kuruppampady',
  Njarakkal: 'Njarakkal via Paravur', Paravur: 'Njarakkal via Paravur',
  Poothotta: 'Poothotta via Tripunithura', Tripunithura: 'Poothotta via Tripunithura',
  Thiruvankulam: 'Thiruvankulam via Ambalamugal', Ambalamugal: 'Thiruvankulam via Ambalamugal',
};

// Kerala places visitors name that are not a stop in the route list.
const OTHER_PLACES = [
  'Thiruvananthapuram', 'Kollam', 'Pathanamthitta', 'Alappuzha', 'Kottayam', 'Idukki',
  'Ernakulam', 'Thrissur', 'Palakkad', 'Malappuram', 'Kozhikode', 'Wayanad', 'Kannur', 'Kasaragod',
  'Angamaly', 'Perumbavoor', 'Kalady', 'Mattoor', 'Kochi', 'Edappally', 'Kakkanad', 'Kalamassery',
  'Vyttila', 'Nedumbassery', 'Chalakudy', 'Koratty', 'Guruvayur', 'Kunnamkulam', 'Thodupuzha',
  'Pala', 'Changanassery', 'Thiruvalla', 'Cherthala', 'Kottarakkara',
];

export const PLACE_NAMES = [...Object.keys(BUS_ROUTES), ...OTHER_PLACES];

// Older or English names, and spellings the recogniser produces.
const ALIASES = [
  [/\b(a ?d[ei] ?sh?[ae]ngh?[ae]ra|adi ?sankara|aadi ?shankara|adishankara)\b/g, 'adi shankara'],
  [/\ba[-. ]+s[-. ]+i[-. ]+e[-. ]+t\b\.?/g, 'asiet'],
  [/\bash?wa? ?me[dt]h?a\b/g, 'ashwamedha'],
  // Degrees, as typed in a hurry or heard ("amtec", "m tech", "B.Tech").
  [/\b(a|e)?m[. ]?-?te(ch|c|k|ck)\b\.?/g, 'mtech'],
  [/\bb(e|ee)?[. ]?-?te(ch|c|k|ck)\b\.?/g, 'btech'],
  [/\bm\.?b\.?a\b\.?/g, 'mba'], [/\bm\.?c\.?a\b\.?/g, 'mca'], [/\bph\.? ?d\b\.?/g, 'phd'],
  [/\b(addmission|admision|admisson|addmision|admition|admissin)(s?)\b/g, 'admission$2'],
  [/\b(colege|collage|collge|clg|colleg)\b/g, 'college'],
  [/\b(libary|libray|librery|liberary)\b/g, 'library'],
  [/\b(hostal|hostle|hostell)\b/g, 'hostel'],
  [/\bprinciple\b(?! (of|behind|component)s?\b)/g, 'principal'],
  [/\bevideya\b/g, 'evide'],
  [/\bdept\b\.?/g, 'department'],
  [/\btrivandrum\b/g, 'thiruvananthapuram'],
  [/\balleppey\b/g, 'alappuzha'],
  [/\bcalicut\b/g, 'kozhikode'],
  [/\btrichur\b/g, 'thrissur'],
  [/\bpalghat\b/g, 'palakkad'],
  [/\bcochin\b(?! (international )?airport)/g, 'kochi'],
  [/\bperumbavur\b/g, 'perumbavoor'],
  [/\b(north )?paravoor\b/g, 'paravur'],
  [/\birinjalakkuda\b/g, 'irinjalakuda'],
  [/\bkodungalloor\b/g, 'kodungallur'],
  [/\bpiravam\b/g, 'piravom'],
  [/\b(alawa|aloa|aluba|alua|aluwa|alluwa|alluva|alva|alwaye)\b/g, 'aluva'],
  // Brahma as the recogniser or a quick typist writes it.
  [/\b(what(?:'s| is)|about|when is) (bhama|bhrama|bramha|brama|brahama|brema)\b/g, '$1 brahma'],
  // "the HoD of C S"
  [/\b((?:hod|head)(?: of)?(?: the)?(?: department of)?|department of) c[ .]*s\b(?![ .]+e\b)/g, '$1 cse'],
];

// One wrong or missing letter in a long, distinctive name ("Perumbavor") is
// repaired. Short names are left alone: they are too close to ordinary words.
const DISTINCT = [...PLACE_NAMES, ...FESTS.map((f) => f.name)]
  .map((n) => n.toLowerCase()).filter((n) => n.length >= 7 && !n.includes(' '));

function oneEditApart(a, b) {
  if (Math.abs(a.length - b.length) > 1) return false;
  let i = 0;
  while (i < a.length && a[i] === b[i]) i += 1;
  const skipA = a.length >= b.length ? 1 : 0;
  const skipB = b.length >= a.length ? 1 : 0;
  return a.slice(i + skipA) === b.slice(i + skipB);
}

// Takes lower-case text.
export function asWritten(query) {
  // Names spelled out letter by letter ("a l u b a") are joined first.
  const joined = query.replace(/\b(?:[a-z][ .-]+){2,}[a-z]\b/g, (run) => run.replace(/[ .-]+/g, ''));
  const aliased = ALIASES.reduce((text, [re, word]) => text.replace(re, word), joined);
  // "a best from Aluva" is how "a bus from Aluva" gets heard.
  const places = PLACE_NAMES.join('|').toLowerCase();
  const known = aliased.replace(new RegExp(`\\bbest(?= (from|to) (${places})\\b)`, 'g'), 'bus');
  return known.replace(/[a-z]{6,}/g, (word) => {
    if (DISTINCT.includes(word) || word === 'advaita') return word; // the philosophy, not our fest Advaiya
    // "Kollam's" or "buses" must not be bent into a name.
    if (word.endsWith('s') && DISTINCT.includes(word.slice(0, -1))) return word;
    return DISTINCT.find((name) => oneEditApart(word, name)) || word;
  });
}

// Landmarks people give as their stop, with the town they are in. Only the
// town is known to be on a route; the stops themselves are not in our list.
export const LANDMARKS = [
  [/\b(u\.? ?c\.?|union christian) college\b/, 'UC College', 'Aluva'],
];
export const landmarkIn = (query) => LANDMARKS.find(([match]) => match.test(query)) || null;

// The place a visitor says they are coming from, or null.
export function placeAsked(query) {
  return PLACE_NAMES.find((name) => new RegExp(`\\b${name.toLowerCase()}\\b`).test(query)) || null;
}
