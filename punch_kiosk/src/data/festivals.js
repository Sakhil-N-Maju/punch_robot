// Our two big festivals, for the Events page and for the chat.
//
// Every line is from the college's own website. Do not add from memory.
//   Brahma '26 and Ashwamedha '26   images/department-newsletters/report481.pdf
//   Brahma '24                      images/department-newsletters/report285.pdf
//   Brahma '25                      event pages of the EBE and AI & DS departments
//   Brahma '23                      department/computer-science-engineering
//   Photos                          gallery page, Brahma '20, '23, '24, '25, '26 and Ashwamedha '26
//                                   (some of 2020 is from the banner of that page)
//   Ashwamedha '22                  images/files/760/Ashwamedha22-Report.pdf, Civil Chronicle December 2022
//   Ashwamedha '26 workshop         Civil Chronicle February 2026; camp: EBE event page
//   Ashwamedha 2019, 2017           CSE department page, student achievements
//   Theme show 2025 result          about/asiet
//   Contests 2023, workshops 2024   department pages, student achievements
//   Brahma 2020, about              campus/co-curricular-activities/brahma
//   start year 2004                 about-us (the Brahma page itself says 2003)
//   Ashwamedha, about               campus/co-curricular-activities/tech-fest-ashwamedha
//
// When the next dates are out, set `next`, for example '5 to 7 February 2027'.
// The page and the chat both pick it up.
const from = (folder) => (...list) => list.map(([file, label]) => ({ src: `/assets/events/${folder}/${file}.jpg`, label }));
const shots = from('brahma');
const techShots = from('ashwamedha');

export const brahma = {
  name: 'Brahma',
  kind: 'National Techno-Cultural Festival',
  tagline: 'Awaken the Creator Within',
  about: 'Our three-day national festival of technology, art and fun.',
  since: '2004',
  last: '6 to 8 February 2026',
  next: null,
  // One slide a year. The first photo is the large one; the rest fill rows of
  // three. `detail` is what the chat says, `highlights` what the slide shows.
  editions: [
    {
      year: '2026', date: '6 to 8 February 2026',
      detail: 'Inaugurated by Padma Bhushan Dr. Shobana. Pro show by K. S. Harisankar and Sayanora Philip.',
      highlights: [
        ['Inauguration', 'Opened by Padma Bhushan Dr. Shobana, dancer and actress, after the Thyagaraja Aradhana.'],
        ['Special guest', 'Dr. C. V. Ananda Bose, Governor of West Bengal, visited on the first day.'],
        ['24-hour hackathon', 'Held in the AI Lab by the AI-IoT Innovations team.'],
        ['On stage', 'Voice of Brahma, Band of Brahma, Choreo Night, rap battle and DJ War.'],
        ['Pro show', 'K. S. Harisankar and Sayanora Philip sang on the final night.'],
        ['Classical arts', 'Kuchipudi, Bharatanatyam, Mohiniyattam and Ragam classical music.'],
      ],
      photos: shots(['2026-stage', 'Main stage'], ['2026-beams', 'Stage lights'], ['2026-crowd', 'The crowd'], ['2026-lights', 'Phone lights']),
    },
    {
      year: '2025', date: null,
      detail: 'Dance on the main stage, an ideathon, Dataverse Expo, GPTales and Knives Out.',
      highlights: [
        ['On stage', 'Classical dance, group dance and choreography under the lights.'],
        ['Theme show', 'The ASIET team won first place.'],
        ['AI and Data Science', 'Dataverse Expo, GPTales and the Knives Out contest.'],
        ['Biomedical', 'An ideathon, and the Mediscope workshop, hands-on with medical equipment.'],
      ],
      photos: shots(['2025-dance', 'Classical dance'], ['2025-lift', 'Choreography'], ['2025-kathak', 'Group dance'], ['2025-street', 'Choreography'], ['2025-crew', 'Group dance'], ['2025-red', 'Choreography'], ['2025-act', 'Choreography']),
    },
    {
      year: '2024', date: '29 February to 2 March 2024',
      detail: 'Theme show "Couture". Sithara Krishnakumar with Project Malabaricus, and Sachin Warrier.',
      highlights: [
        ['Opening', 'Thyagaraja Aradhana, then a violin concert by R. K. Shriram Kumar.'],
        ['Theme show', '"Couture", with college teams in costume.'],
        ['Workshops', 'Game development with Unity, and an AR game hackathon.'],
        ['Music night', 'Sithara Krishnakumar with Project Malabaricus, and Sachin Warrier.'],
      ],
      photos: shots(['2024-folk', 'Theme show'], ['2024-green', 'Theme show'], ['2024-silver', 'Theme show'], ['2024-gold', 'Theme show'], ['2024-red', 'Theme show'], ['2024-stage', 'Theme show'], ['2024-fashion', 'Theme show']),
    },
    {
      year: '2023', date: '30 March to 1 April 2023',
      detail: 'Over 45 cultural programmes and 70 technical events.',
      highlights: [
        ['Cultural', 'Over 45 programmes across three days.'],
        ['Technical', 'More than 70 technical events, with workshops.'],
        ['Contests', 'Knives Out, Glowball, RJ Hunt, JAM and doodle art.'],
        ['Pro shows', 'Live music on the main stage.'],
      ],
      photos: shots(['2023-stage', 'Pro show stage'], ['2023-flowers', 'Stage lights'], ['2023-crowd', 'The crowd'], ['2023-fans', 'In the crowd']),
    },
    {
      year: '2020', date: '27 to 29 February 2020',
      detail: 'Thyagaraja Aradhana, dance, and a pro show by the band Agam.',
      highlights: [
        ['Opening', 'Thyagaraja Aradhana, sung together on the main stage.'],
        ['Traditional arts', 'Bharatanatyam, and melam on the campus.'],
        ['On stage', 'Theme show, choreography and Voice of Brahma.'],
        ['Pro show', 'The band Agam closed the festival.'],
      ],
      photos: shots(['2020-choreo', 'Choreography'], ['dance', 'Dance'], ['aradhana', 'Thyagaraja Aradhana'], ['melam', 'Melam'], ['bharatanatyam', 'Bharatanatyam'], ['2020-theme', 'Theme show'], ['2020-wings', 'Theme show']),
    },
  ],
};

export const ashwamedha = {
  name: 'Ashwamedha',
  kind: 'National-Level Technical Festival',
  about: 'Students from across the country compete in coding, robotics, hackathons and design.',
  last: '5 February 2026',
  next: null,
  editions: [
    {
      year: '2026', date: '5 February 2026',
      detail: 'Inaugurated by G. Venkataraman of CyberGrid Solutions, with a cybersecurity talk by Anoop K of Cochin International Airport.',
      highlights: [
        ['Inauguration', 'By G. Venkataraman, Executive Director of CyberGrid Solutions.'],
        ['Tech talk', 'Anoop K, Chief Information Security Officer of Cochin International Airport.'],
        ['Startup 360', 'A conclave on starting your own company.'],
        ['Workshop and camp', '3D modelling with SketchUp, and a free dental camp.'],
      ],
      photos: techShots(['2026-sign', 'Ashwamedha on campus'], ['2026-rescue', 'Fire and rescue display'], ['2026-stalls', 'Exhibition stalls']),
    },
    {
      year: '2023', date: null,
      detail: 'Students joined from across the country, and the stunt shows drew the biggest crowds.',
      highlights: [
        ['National event', 'Students joined from across the country.'],
        ['Stunt shows', 'The professional stunt shows were the crowd favourite.'],
      ],
      photos: techShots(['2023-logo', 'Logo launch']),
    },
    {
      year: '2022', date: '22 December 2022',
      detail: 'Over 200 students took part, in events like robot soccer, paintball, Knives Out and virtual reality games.',
      highlights: [
        ['Turnout', 'Over 200 students from top colleges in Kerala.'],
        ['Contests', 'Robot soccer, Knives Out, blind coding, circuit bomb and treasure hunt.'],
        ['Workshops', 'Flask, ROS, CAD modelling, and 3D design and printing.'],
        ['Fun and shows', 'Paintball, virtual reality, a mentalist and a stunt show.'],
      ],
      photos: techShots(['2022-prize', 'Prize winners'], ['2022-campus', 'Campus on the day'], ['2022-paintball', 'Paintball'], ['2022-archeo', 'Archeo, bridge building']),
    },
    {
      // The gallery gives no year for these photos.
      year: 'Earlier', date: null, title: 'Earlier years',
      detail: 'Bike and cycle stunt shows, gaming and coding contests.',
      highlights: [
        ['Stunt shows', 'Motorbike and cycle stunts on the basketball court.'],
        ['2019 contests', 'PUBG tournament, a hacking challenge and 2D development.'],
        ['2017 contests', 'FIFA gaming and idea pitching.'],
      ],
      photos: techShots(['earlier-letters', 'Ashwamedha on campus'], ['earlier-motorbike', 'Motorbike stunts'], ['earlier-wheelie', 'Cycle stunts'], ['earlier-stunt', 'Stunt show'], ['earlier-team', 'The student team']),
    },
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

const FESTIVALS = { Brahma: brahma, Ashwamedha: ashwamedha };

// The edition named in the question: "brahma 2024", "brahma 24".
export const editionIn = (fest, q) => fest.editions.find((e) => /^\d/.test(e.year) && new RegExp(`\\b(20)?${e.year.slice(2)}\\b`).test(q));

export function festAnswer(name, q) {
  const fest = FESTIVALS[name];
  if (!fest) return null;
  const edition = editionIn(fest, q);
  if (edition) {
    const when = !edition.date ? `Here is ${name} ${edition.year}` : `${name} was held ${/ to /.test(edition.date) ? 'from' : 'on'} ${edition.date}`;
    return `${when}. ${edition.detail}`;
  }
  const year = /\b20\d\d\b/.exec(q)?.[0];
  const known = fest.editions.map((e) => e.year).filter((y) => /^\d/.test(y));
  if (year) return year > known[0] ? held(fest) : `I don't have details of ${name} ${year}. I can tell you about ${list(known)}.`;
  return ANSWERS[name]?.find(([re]) => re.test(q.replace(/\bband of brahma\b/g, 'contest')))?.[1]() || null;
}
