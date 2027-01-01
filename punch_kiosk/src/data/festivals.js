// Our two big festivals, for the Events page and for the chat.
//
// Every line is from the college's own website. Do not add from memory.
//   Brahma '26 and Ashwamedha '26   images/department-newsletters/report481.pdf
//   Brahma '24                      images/department-newsletters/report285.pdf
//   Brahma '25                      event pages of the EBE and AI & DS departments
//   Brahma '23                      department/computer-science-engineering
//   Brahma 2020, about              campus/co-curricular-activities/brahma
//   start year 2004                 about-us (the Brahma page itself says 2003)
//   Ashwamedha, about               campus/co-curricular-activities/tech-fest-ashwamedha
//
// When the next dates are out, set `next`, for example '5 to 7 February 2027'.
// The page and the chat both pick it up.
export const brahma = {
  name: 'Brahma',
  kind: 'National Techno-Cultural Festival',
  tagline: 'Awaken the Creator Within',
  about: 'Brahma is our three-day national festival of technology, art and fun. It opens with the Thyagaraja Aradhana, a Carnatic music tribute to Saint Thyagaraja, and closes with a pro show on the main stage.',
  since: '2004',
  length: '3 days',
  last: '6 to 8 February 2026',
  next: null,
  photos: [
    { src: '/assets/events/brahma/dance.jpg', label: 'Dance' },
    { src: '/assets/events/brahma/bharatanatyam.jpg', label: 'Bharatanatyam' },
    { src: '/assets/events/brahma/aradhana.jpg', label: 'Thyagaraja Aradhana' },
    { src: '/assets/events/brahma/melam.jpg', label: 'Melam' },
    { src: '/assets/events/brahma/theme-show.jpg', label: 'Theme show' },
    { src: '/assets/events/brahma/sign.jpg', alt: 'Lit BRAHMA letters on the campus' },
  ],
  edition: "Brahma '26",
  days: [
    { day: 'Day 1', date: '6 February', items: ['Thyagaraja Aradhana', 'Inauguration by Padma Bhushan Dr. Shobana', 'Visit of Dr. C. V. Ananda Bose, Governor of West Bengal', 'Melam and Ragam classical music', '24-hour hackathon begins', 'Theme show'] },
    { day: 'Day 2', date: '7 February', items: ['Kuchipudi performance', 'Step n Synchro dance contest', 'Voice of Brahma final', 'Band of Brahma', 'Rap battle and short films', 'Choreo Night'] },
    { day: 'Day 3', date: '8 February', items: ['DJ War', 'RJ Hunt', 'Spot dance', 'Fun Zone', 'Pro show with K. S. Harisankar and Sayanora Philip'] },
  ],
  contests: ['Voice of Brahma', 'Band of Brahma', 'Choreo Night', 'Theme Show', 'Step n Synchro', 'Ragam classical music', 'Bharatanatyam', 'Mohiniyattam', 'Mime', 'Short film', 'Rap Battle', 'RJ Hunt', 'DJ War', '24-hour Hackathon', 'WebCraft'],
  past: [
    { year: '2025', detail: 'Ideathon, Mediscope workshop, Dataverse Expo, GPTales and Knives Out' },
    { year: '2024', detail: '29 February to 2 March. Sithara Krishnakumar with Project Malabaricus, and Sachin Warrier' },
    { year: '2023', detail: '30 March to 1 April. Over 45 cultural programmes and 70 technical events' },
    { year: '2020', detail: '27 to 29 February. Pro show by the band Agam' },
  ],
};

export const ashwamedha = {
  name: 'Ashwamedha',
  kind: 'National-Level Technical Festival',
  about: 'Ashwamedha is our technical festival, where students from across the country compete in coding, robotics, hackathons, circuit design, mechanical design and software development.',
  last: '5 February 2026',
  next: null,
  photo: '/assets/campus/fests/02.jpg',
  edition: "Ashwamedha '26",
  highlights: [
    'Inaugurated by G. Venkataraman, Executive Director of CyberGrid Solutions',
    'Technology and cybersecurity talk by Anoop K, Chief Information Security Officer of Cochin International Airport',
    'Startup 360 conclave on entrepreneurship',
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

export function festAnswer(name, q) {
  return ANSWERS[name]?.find(([re]) => re.test(q.replace(/\bband of brahma\b/g, 'contest')))?.[1]() || null;
}
