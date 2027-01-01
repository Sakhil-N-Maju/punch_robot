// Our two big festivals, for the Events page and for the chat.
//
// Every line is from the college's own website. Do not add from memory.
//   Brahma '26 and Ashwamedha '26   images/department-newsletters/report481.pdf
//   Brahma '24                      images/department-newsletters/report285.pdf
//   Brahma '25                      event pages of the EBE and AI & DS departments
//   Brahma '23                      department/computer-science-engineering
//   Photos                          gallery page, Brahma '20, '23, '24, '25, '26 and Ashwamedha '26
//                                   (the 2020 set is from the banner of that page)
//   Brahma 2020, about              campus/co-curricular-activities/brahma
//   start year 2004                 about-us (the Brahma page itself says 2003)
//   Ashwamedha, about               campus/co-curricular-activities/tech-fest-ashwamedha
//
// When the next dates are out, set `next`, for example '5 to 7 February 2027'.
// The page and the chat both pick it up.
const shots = (...list) => list.map(([file, label, position]) => ({ src: `/assets/events/brahma/${file}.jpg`, label, position }));
const SIX = ['a a a b', 'a a a b', 'D D c c', 'T T c c', 'd e e f', 'd e e f'];

export const brahma = {
  name: 'Brahma',
  kind: 'National Techno-Cultural Festival',
  tagline: 'Awaken the Creator Within',
  about: 'Our three-day national festival of technology, art and fun.',
  since: '2004',
  last: '6 to 8 February 2026',
  next: null,
  // layout: the bento grid, four tiles wide. a, b, c ... are the photos in
  // order, D is the date and T the text.
  editions: [
    {
      year: '2026', date: '6 to 8 February 2026',
      detail: 'Inaugurated by Padma Bhushan Dr. Shobana. Pro show by K. S. Harisankar and Sayanora Philip.',
      photos: shots(['2026-beams', 'Pro show night'], ['2026-crowd', 'The crowd'], ['2026-rays', 'Stage lights'], ['2026-stage', 'Main stage'], ['2026-lights', 'Phone lights at the pro show', 'bottom']),
      layout: ['a a b c', 'a a b c', 'D D d d', 'T T d d', 'e e e e'],
    },
    {
      year: '2025', date: null,
      detail: 'Dance on the main stage, an ideathon, Dataverse Expo, GPTales and Knives Out.',
      photos: shots(['2025-dance', 'Classical dance'], ['2025-kathak', 'Group dance', '47%'], ['2025-lift', 'Choreography'], ['2025-group', 'Choreography', '52%'], ['2025-act', 'Choreography'], ['2025-crew', 'Group dance', '64%']),
      layout: SIX,
    },
    {
      year: '2024', date: '29 February to 2 March 2024',
      detail: 'Theme show "Couture". Sithara Krishnakumar with Project Malabaricus, and Sachin Warrier.',
      photos: shots(['2024-green', 'Theme show'], ['2024-silver', 'Theme show', '47%'], ['2024-stage', 'Theme show'], ['2024-walk', 'Theme show', '44%'], ['2024-red', 'Theme show'], ['2024-fashion', 'Theme show', '46%']),
      layout: SIX,
    },
    {
      year: '2023', date: '30 March to 1 April 2023',
      detail: 'Over 45 cultural programmes and 70 technical events.',
      photos: shots(['2023-crowd', 'Pro show crowd'], ['2023-fans', 'In the crowd']),
      layout: ['a a a b', 'a a a b', 'D D T T'],
    },
    {
      year: '2020', date: '27 to 29 February 2020',
      detail: 'Thyagaraja Aradhana, dance, and a pro show by the band Agam.',
      photos: shots(['dance', 'Dance'], ['bharatanatyam', 'Bharatanatyam'], ['melam', 'Melam'], ['sign', 'Brahma on campus'], ['aradhana', 'Thyagaraja Aradhana'], ['theme-show', 'Theme show', '45%']),
      layout: ['a a b b', 'a a b b', 'D D c c', 'T T c c', 'd e e f', 'd e e f'],
    },
  ],
};

export const ashwamedha = {
  name: 'Ashwamedha',
  kind: 'National-Level Technical Festival',
  about: 'Students from across the country compete in coding, robotics, hackathons and design.',
  last: '5 February 2026',
  next: null,
  photos: [
    { src: '/assets/events/ashwamedha/sign.jpg', label: 'Ashwamedha on campus' },
    { src: '/assets/events/ashwamedha/robot.jpg', label: 'Robot dog' },
  ],
};

const list = (items) => `${items.slice(0, -1).join(', ')} and ${items[items.length - 1]}`;

const held = (fest) => (fest.next
  ? `The next ${fest.name} is on ${fest.next}.`
  : `The last ${fest.name} was held ${/ to /.test(fest.last) ? 'from' : 'on'} ${fest.last}. I don't have the next dates yet, so please ask at the reception desk.`);

// What the visitor asked about the festival. Null means the general answer fits.
const ANSWERS = {
  Brahma: [
    [/\b(when|dates?)\b/, () => held(brahma)],
    [/\b(how long|how many days|duration)\b/, () => 'Brahma runs for three days.'],
    [/\b(who|which|what)\b.*\b(inaugurat\w*|chief guests?|guests?)\b/, () => "Brahma '26 was inaugurated by Padma Bhushan Dr. Shobana, the dancer and actress. Dr. C. V. Ananda Bose, Governor of West Bengal, also visited on the first day."],
    [/\b(pro ?shows?|singers?|artists?|celebrit\w+|bands?|concerts?|perform(ed|ers?|ing|s)?|sang|sing)\b/, () => "The pro show at Brahma '26 was by singers K. S. Harisankar and Sayanora Philip. In 2024 we had Sithara Krishnakumar with Project Malabaricus, and Sachin Warrier."],
    [/\b(events?|competitions?|contests?|programs?|programmes?|activities|participate|take part|join|happens?)\b/, () => `Brahma has contests like ${list(['Voice of Brahma', 'Band of Brahma', 'Choreo Night', 'theme show', 'mime', 'RJ Hunt'])}, plus a 24-hour hackathon and a pro show. The full list is on our Events page.`],
  ],
  Ashwamedha: [
    [/\b(when|dates?)\b/, () => held(ashwamedha)],
    [/\b(who|which|what)\b.*\b(inaugurat\w*|chief guests?|guests?|speakers?)\b/, () => "Ashwamedha '26 was inaugurated by G. Venkataraman, Executive Director of CyberGrid Solutions. Anoop K, Chief Information Security Officer of Cochin International Airport, also spoke."],
    [/\b(events?|competitions?|contests?|programs?|programmes?|activities|participate|take part|join|happens?)\b/, () => 'Ashwamedha has contests in coding, robotics, circuit design, mechanical design and software development, along with hackathons, talks and workshops.'],
  ],
};

// The edition named in the question: "brahma 2024", "brahma 24".
export const editionIn = (q) => brahma.editions.find((e) => new RegExp(`\\b(20)?${e.year.slice(2)}\\b`).test(q));

export function festAnswer(name, q) {
  const edition = name === 'Brahma' && editionIn(q);
  if (edition) return `${edition.date ? `Brahma was held from ${edition.date}` : `Here is Brahma ${edition.year}`}. ${edition.detail}`;
  const year = name === 'Brahma' && /\b20\d\d\b/.exec(q)?.[0];
  if (year) return year > brahma.editions[0].year ? held(brahma) : `I don't have details of Brahma ${year}. I can tell you about ${list(brahma.editions.map((e) => e.year))}.`;
  return ANSWERS[name]?.find(([re]) => re.test(q.replace(/\bband of brahma\b/g, 'contest')))?.[1]() || null;
}
