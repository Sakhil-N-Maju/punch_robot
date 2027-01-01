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
  [/\bcapital of india\b|\bindia'?s capital\b/, 'The capital of India is New Delhi.'],
  [/\bcapital of kerala\b|\bkerala'?s capital\b/, 'The capital of Kerala is Thiruvananthapuram.'],
  [/\bhow many states\b.*\bindia\b|\bstates (are there )?in india\b/, 'India has 28 states and 8 union territories.'],
  [/\bhow many districts\b.*\bkerala\b/, 'Kerala has 14 districts.'],
  [/\b(when|what year)\b.*\bindia\b.*\bindependen(t|ce)\b|\bindependence day\b.*\bindia\b/, 'India became independent on 15 August 1947.'],
  [/\brepublic day\b/, 'Republic Day is 26 January. India became a republic on that day in 1950.'],
  [/\b(father|architect|who (wrote|drafted))\b.*\bindian constitution\b|\bconstitution of india\b.*\b(who|father)\b|\bwho\b.*\bconstitution of india\b/, 'Dr. B. R. Ambedkar chaired the committee that drafted the Constitution of India.'],
  [/\bwho (is|was) (dr\.? )?(a\.? ?p\.? ?j\.? )?abdul kalam\b/, 'Dr. A. P. J. Abdul Kalam was a scientist and the 11th President of India, from 2002 to 2007. Our university, KTU, is named after him.'],
  [/\bfirst president of india\b/, 'Dr. Rajendra Prasad was the first President of India.'],
  [/\bfirst prime minister of india\b/, 'Jawaharlal Nehru was the first Prime Minister of India.'],
  [/\blargest ocean\b|\bbiggest ocean\b/, 'The Pacific Ocean is the largest ocean.'],
  [/\bhow many planets\b/, 'There are eight planets in our solar system.'],
  [/\blargest planet\b|\bbiggest planet\b/, 'Jupiter is the largest planet in our solar system.'],
  [/\b(tallest|highest) mountain\b/, 'Mount Everest is the highest mountain in the world, 8,849 metres above sea level.'],
  [/\bspeed of light\b/, 'Light travels at about 300,000 kilometres a second in a vacuum.'],
  [/\bboiling point of water\b/, 'Water boils at 100 degrees Celsius at sea level.'],
  [/\bwho (invented|made) (the )?telephone\b/, 'Alexander Graham Bell was granted the patent for the telephone in 1876.'],
  [/\bwho (invented|made) (the )?(light ?bulb|electric bulb|bulb)\b/, 'Thomas Edison made the first practical light bulb in 1879. Joseph Swan and others had made earlier versions.'],
  [/\bwho (discovered|found) gravity\b|\blaw of gravity\b.*\bwho\b/, 'Isaac Newton described the law of gravity, in 1687.'],
  [/\bwho painted (the )?mona lisa\b/, 'Leonardo da Vinci painted the Mona Lisa.'],
  [/\bwho wrote (romeo and juliet|hamlet|macbeth)\b/, 'William Shakespeare wrote it.'],
  [/\bfather of (the )?computers?\b/, 'Charles Babbage is called the father of the computer.'],
  [/\bfather of (artificial intelligence|ai)\b/, 'John McCarthy, who coined the term in the 1950s, is often called the father of artificial intelligence.'],
  [/\bfull form of cpu\b|\bcpu stand for\b/, 'CPU stands for Central Processing Unit.'],
  [/\bfather of (the|our) nation\b|\bfather of india\b/, 'Mahatma Gandhi is called the father of the nation in India.'],
];
// "the national animal of Australia" is not for this list.
const ELSEWHERE = /\b(national|father)\b.*\b(of|in) (?!india\b|our\b|the nation|this country|the country)[a-z]+/;

export function generalFact(q) {
  if (ELSEWHERE.test(q)) return null;
  return FACTS.find(([pattern]) => pattern.test(q))?.[1] || null;
}
