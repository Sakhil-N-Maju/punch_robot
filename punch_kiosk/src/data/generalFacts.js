// Settled facts about India and Kerala that visitors ask and the small model
// got wrong (31 Dec 2026: it named an elephant as the national animal and a
// made-up king as the author of the Ramayana). Nothing here may change with
// time: no office holders, prices or records.
const FACTS = [
  [/\bnational animal\b/, 'The national animal of India is the Bengal tiger.'],
  [/\bnational bird\b/, 'The national bird of India is the Indian peafowl, the peacock.'],
  [/\bnational flower\b/, 'The national flower of India is the lotus.'],
  [/\bnational fruit\b/, 'The national fruit of India is the mango.'],
  [/\bnational tree\b/, 'The national tree of India is the banyan.'],
  [/\bnational anthem\b/, 'The national anthem of India is Jana Gana Mana, written by Rabindranath Tagore.'],
  [/\bnational song\b/, 'The national song of India is Vande Mataram, written by Bankim Chandra Chattopadhyay.'],
  [/\bnational aquatic animal\b/, 'The national aquatic animal of India is the Ganges river dolphin.'],
  [/\bstate animal\b.*\bkerala\b|\bkerala\b.*\bstate animal\b/, 'The state animal of Kerala is the Indian elephant.'],
  [/\bstate bird\b.*\bkerala\b|\bkerala\b.*\bstate bird\b/, 'The state bird of Kerala is the great hornbill.'],
  [/\bstate flower\b.*\bkerala\b|\bkerala\b.*\bstate flower\b/, 'The state flower of Kerala is the kanikonna, the golden shower.'],
  [/\bstate fruit\b.*\bkerala\b|\bkerala\b.*\bstate fruit\b/, 'The state fruit of Kerala is the jackfruit.'],
  [/\bwho (wrote|is the author of|composed)\b.*\b(ramayana|ramayanam)\b/, 'The Ramayana was composed by the sage Valmiki, in Sanskrit. In Malayalam, the best loved version is by Ezhuthachan.'],
  [/\bwho (wrote|is the author of|composed)\b.*\bmahabharat(a|ham|am)?\b/, 'The Mahabharata is traditionally credited to the sage Vyasa.'],
  [/\bwho (wrote|is the author of|composed)\b.*\bbhagav?ad ?(gita|geeta)\b/, 'The Bhagavad Gita is part of the Mahabharata, traditionally credited to the sage Vyasa.'],
  [/\b(what is|about|why).*\bonam\b(?!.*\b(date|when|holiday)\b)/, "Onam is Kerala's harvest festival, celebrated in the month of Chingam, around August or September. It welcomes the legendary King Mahabali home, with flower carpets, the Onam sadya feast and boat races."],
  [/\b(what is|about|why).*\bvishu\b/, "Vishu is the Malayalam New Year festival, celebrated around the middle of April. The day begins with seeing the Vishukkani, an arrangement of auspicious things."],
  [/\b(kerala piravi|kerala day|when was kerala (formed|created|founded))\b/, 'Kerala was formed on 1 November 1956, and that day is celebrated as Kerala Piravi.'],
  [/\bfirst (woman|female|lady) prime minister of india\b/, 'Indira Gandhi was the first woman Prime Minister of India. She served from 1966 to 1977, and again from 1980 to 1984.'],
  [/\bfather of (the|our) nation\b|\bfather of india\b/, 'Mahatma Gandhi is called the father of the nation in India.'],
];
// "the national animal of Australia" is not for this list.
const ELSEWHERE = /\b(national|father)\b.*\b(of|in) (?!india\b|our\b|the nation|this country|the country)[a-z]+/;

export function generalFact(q) {
  if (ELSEWHERE.test(q)) return null;
  return FACTS.find(([pattern]) => pattern.test(q))?.[1] || null;
}
