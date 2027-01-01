// Rules that answer the exact thing asked ("M.Tech admission", "library
// rules", "seats in ECE") before chatEngine.js's older, broader rules get a
// chance to answer with a general paragraph.
//
// Every fact comes from asietContent.js or from the reviewed website pages in
// Kiosk/ragd/data/sources/. Where the college has not given us the fact, the
// reply says so and names who to ask. Questions for this file are in
// Kiosk/eval/visitor_*.tsv.
import {
  institution, contact, programs, admissions, placement, helplines, facilities,
  facultyDirectory, departmentDetails, innovationCenters,
} from './asietContent.js';

import { generalFact } from './generalFacts.js';
import { workOf } from './departmentWork.js';

const line = (label) => contact.lines.find((l) => l.label === label).value;
const ADMISSIONS_DESK = line('Admissions Desk');
const OFFICE = contact.phones[0];
const facility = (key) => facilities.find((f) => f.key === key);
const list = (items) => (items.length < 2 ? items.join('') : `${items.slice(0, -1).join(', ')} and ${items[items.length - 1]}`);
const plainLab = (lab) => (lab.name || lab).replace(/\s*\(.*\)/, '');

// ---- Courses ----------------------------------------------------------------

const APPLY = `Apply at ${admissions.portal} or call our Admissions Desk on ${ADMISSIONS_DESK}.`;

const MTECH = [
  [/computer|\bcse?\b/, 'Computer Science & Engineering'],
  [/power|electrical|\beee\b|\bpeps\b/, 'Power Electronics & Power Systems'],
  [/vlsi|embedded|electronics|\bece\b/, 'VLSI & Embedded Systems'],
];

const HOW_TO_JOIN = {
  mtech: (q) => {
    const branch = MTECH.find(([re]) => re.test(q))?.[1];
    return `${branch ? `Yes, we offer M.Tech in ${branch}.` : `We offer M.Tech in ${list(MTECH.map(([, name]) => name))}.`}`
      + ' You need a related B.Tech with a CGPA of 6.0 or more. A valid GATE score is preferred, and vacant seats may go to applicants without GATE.'
      + ` ${APPLY}`;
  },
  mba: () => `For our two-year MBA you need any recognised degree with at least 50%, and a valid CAT, CMAT or KMAT score, followed by a group discussion and interview. ${APPLY}`,
  mca: () => `For our two-year MCA you need a degree with at least 50% (45% for reserved categories) and a valid LBS MCA entrance score, followed by a group discussion and interview. There are 60 seats. ${APPLY}`,
  phd: () => `We offer PhD programmes in ${list(programs.phd)}. For PhD admission, please call PG Admissions on ${line('PG Admissions')}.`,
  nri: () => `15% of our B.Tech seats are NRI quota, for dependents of NRIs who meet KTU's academic eligibility. No entrance test is needed. ${APPLY}`,
  management: () => `B.Tech management quota needs 10+2 with at least 45% in Physics, Chemistry and Maths, and a valid KEAM rank. ${APPLY}`,
  btech: () => 'For B.Tech you need 10+2 with at least 45% in Physics, Chemistry and Maths, and a valid KEAM rank. Merit seats go through the Kerala government allotment, and only NRI quota applicants are exempt from the entrance test.'
    + ` For management or NRI seats, apply at ${admissions.portal} or call our Admissions Desk on ${ADMISSIONS_DESK}.`,
  any: () => `You can apply at ${admissions.portal} or call our Admissions Desk on ${ADMISSIONS_DESK}. B.Tech goes by KEAM rank, M.Tech by GATE, MBA by CAT, CMAT or KMAT, and MCA by the LBS entrance. Which course are you interested in?`,
};

const ENTRANCE = /\b(keam|gate (score|required|compulsory|needed|necessary|qualified)|without gate|is gate (must|mandatory)|cat|cmat|kmat|lbs)\b/;
const JOINING = /\b(admissions?|admit(ted)?|apply|application|join(ing)?|enrol\w*|eligib\w*|qualif\w*|criteria|requirements?|(minimum|cut ?off|pass) marks?|marks? (needed|required)|cut ?off|rank|quota|counsell?ing|get (a )?seat|get into|(want|like|wish|planning) to (do|study|take|pursue)|entrance|age limit)\b/;
// Joining something that is not a course.
const NOT_A_COURSE = /\b(clubs?|ieee|nss|iedc|tbi|tinkerhub|library|hostel|placements?|jobs?|staff|faculty job|gym|team|scholarships?|ranking|kirf|fee|fees)\b/;

function courseIn(q, departments) {
  if (/\bmtech\b|\bmasters? (degree )?in (engineering|computer|vlsi|power)/.test(q)) return 'mtech';
  if (/\bmba\b|business (school|administration)/.test(q)) return 'mba';
  if (/\bmca\b|computer applications?/.test(q)) return 'mca';
  if (/\b(phd|doctora\w+|doctorate)\b/.test(q)) return 'phd';
  if (/\bnri\b/.test(q)) return 'nri';
  if (/\bmanagement (quota|seats?)\b/.test(q)) return 'management';
  if (/\b(btech|engineering|keam)\b/.test(q) || departments.length) return 'btech';
  if (/\bgate\b/.test(q) && ENTRANCE.test(q)) return 'mtech';
  if (/\b(cat|cmat|kmat)\b/.test(q)) return 'mba';
  if (/\blbs\b/.test(q)) return 'mca';
  return null;
}

const UNLISTED = [
  [/\bbca\b/, 'BCA'], [/\bbba\b/, 'BBA'], [/\bb\.? ?com\b/, 'B.Com'], [/\bb\.? ?sc\b/, 'B.Sc'], [/\bm\.? ?sc\b/, 'M.Sc'],
  [/\bb\.? ?arch\b|\barchitecture (course|degree|admission)/, 'Architecture'], [/\bmbbs\b|\bmedicine\b/, 'MBBS'],
  [/\bnursing\b/, 'Nursing'], [/\bpharmacy\b|\bb\.? ?pharm\b/, 'Pharmacy'], [/\bllb\b|\blaw (course|degree)/, 'Law'],
  [/\bpolytechnic\b/, 'polytechnic courses'],
  [/\baero(nautical|space)\b/, 'Aeronautical Engineering'], [/\bchemical (engineering|branch|department)/, 'Chemical Engineering'],
  [/\bfood tech\w*/, 'Food Technology'], [/\bbio ?tech\w*/, 'Biotechnology'], [/\bautomobile (engineering|branch)/, 'Automobile Engineering'],
  [/\bmarine engineering\b/, 'Marine Engineering'], [/\bpetroleum\b/, 'Petroleum Engineering'],
  [/\bagricultur\w+/, 'Agricultural Engineering'], [/\binformation technology\b/, 'Information Technology'],
];
const OFFERED = /\b((do|does) (you|this|the|your|asiet)|(is|are) there|have|offer\w*|available|provide|teach|course|courses|branch|admission|join|study)\b/;

// ---- Departments --------------------------------------------------------------

const seatsOf = (dept) => (departmentDetails[dept.key]?.programs || [])
  .filter((p) => p.intake).map((p) => ({ name: p.name, intake: p.intake }));

function seatsReply(q, departments) {
  if (/\bmca\b/.test(q)) return 'Our MCA has 60 seats: half government quota and half management quota.';
  if (/\bmba\b/.test(q)) return `I don't have the number of MBA seats. Please call our Admissions Desk on ${ADMISSIONS_DESK}.`;
  const depts = departments.length ? departments : facultyDirectory;
  let seats = depts.flatMap(seatsOf);
  if (/\bmtech\b/.test(q)) seats = seats.filter((s) => s.name.startsWith('M.Tech'));
  else if (!departments.length || /\bbtech\b/.test(q)) seats = seats.filter((s) => s.name.startsWith('B.Tech'));
  // "AI" and "Data Science" are one department with two courses.
  if (departments.length === 1 && departments[0].key === 'AIDS') {
    if (/data science|\bds\b/.test(q) && !/\bai\b|artificial/.test(q)) seats = seats.filter((s) => /Data Science/.test(s.name));
    else if (!/data science|\bds\b/.test(q)) seats = seats.filter((s) => /Artificial/.test(s.name));
  }
  if (!seats.length) return `I don't have that seat number. Please call our Admissions Desk on ${ADMISSIONS_DESK}.`;
  const short = (name) => name.replace(/Computer Science & Engineering \((.+)\)/, '$1');
  if (!departments.length) return `Yearly seats for ${seats[0].name.split(' ')[0]}: ${list(seats.map((s) => `${short(s.name).replace(/^[BM]\.Tech /, '')} ${s.intake}`))}.`;
  return `We have ${list(seats.map((s) => `${s.intake} seats a year for ${short(s.name)}`))}.`;
}

function departmentReply(dept) {
  const d = departmentDetails[dept.key] || {};
  if (dept.key === 'MBA') return `Our Business School is headed by ${dept.hod}. The two-year MBA offers Finance, Human Resources, Marketing and Operations. Ask me about MBA admission if you would like to join.`;
  const seats = seatsOf(dept);
  const labs = (d.labs || []).slice(0, 3).map(plainLab);
  return [
    `Our ${dept.name} department${d.established ? `, started in ${d.established},` : ''} is headed by ${dept.hod} and has ${dept.members.length} faculty members.`,
    dept.key === 'MCA' ? 'The two-year MCA has 60 seats.' : '',
    seats.length ? `Yearly seats: ${list(seats.map((s) => `${s.name} ${s.intake}`))}.` : '',
    labs.length ? `Labs include ${list(labs)}.` : '',
  ].filter(Boolean).join(' ');
}

const ABOUT = /^((can|could) you )?(please )?(tell me (more )?(about|on)|(know |details? |info(rmation)? )?about|(give )?(me )?details (of|about|on)|explain|describe|what about|how is|i want to know about)\b/;

// ---- Places not drawn on the map ------------------------------------------------

const UNMAPPED = [
  [/\bparking\b|\bpark (my|the|a)\b/, 'Parking'],
  [/\breception\b|\bfront desk\b/, 'The reception desk'],
  [/\bhostel/, 'The hostel'], [/\b(gym|fitness)\b/, 'The gym'], [/\bfab ?lab\b/, 'The Fab Lab'],
  [/\b(iedc|tbi)\b/, 'The IEDC and TBI space'], [/\blift|elevator/, 'The lift'],
  [/\b(basket ?ball|volley ?ball|badminton|tennis) court/, 'The sports court'],
  [/\b(atm|bank)\b/, 'The Bank of Baroda branch'],
  [/\bstaff ?room|faculty room/, 'That staff room'],
  [/\bclass ?(room)?s?\b/, 'Your classroom'],
  [/\b(cse|computer science)\b/, 'The Computer Science department'],
  [/\b(ece|electronics)\b/, 'The Electronics department'], [/\b(eee|electrical)\b/, 'The Electrical department'],
  [/\brobotics\b/, 'The Robotics department'], [/\bbiomedical\b/, 'The Biomedical department'],
];
const WHERE = /\b(where|which (floor|block|building)|evide(ya)?|how (do|can) i (get|go) to|way to|location of)\b/;

// ---- Department facts, events and committees ---------------------------------------

const say2 = (items) => list(items.map((i) => i.replace(/ — /g, ', ')));
// The newest four, short enough to be spoken.
const workSaid = (key, kind) => workOf(key)[kind].slice(0, 4).map((w) => w.title + (w.date && !w.title.includes(w.date) ? ` (${w.date})` : '')).join('; ');
const DEPARTMENT_FACTS = [
  ['dept-achievements', /\b(achievements?|awards?|won|win|prizes?|accomplish\w*)\b/,
    (d, name, key) => workSaid(key, 'achievements') && `Achievements of our ${name} department: ${workSaid(key, 'achievements')}.`],
  ['dept-projects', /\bprojects?\b(?!.*\bfund)/,
    (d, name, key) => workSaid(key, 'projects') && `Student projects from our ${name} department include ${workSaid(key, 'projects')}.`],
  ['dept-research', /\b(research|patents?|publications?|journals?|funded)\b/,
    (d, name) => (d.research ? `Our ${name} department has ${d.research.patents} patents, ${d.research.journalPublications} journal papers, ${d.research.conferencePublications} conference papers and ${d.research.books} books. Its largest funded project is "${d.research.fundedProjects[0].title}", funded by ${d.research.fundedProjects[0].funder}.`
      : /Communication/.test(name) && `Our ${name} department is an approved KTU research centre and offers a PhD. Its research spaces include the ${list((d.labs || []).map((l) => l.name || l).filter((l) => /cent(er|re)/i.test(l)))}.`)],
  ['dept-partners', /\b(compan(y|ies)|collaborat\w*|partners?|mous?|tie ?-?ups?|industry)\b(?!.*\bplacement)/,
    (d, name) => d.collaborations && `Our ${name} department works with ${say2(d.collaborations)}.`],
  ['dept-addons', /\b(add ?-?on|value added|extra|certificate) (courses?|programs?|programmes?)\b/,
    (d, name) => d.addOnPrograms && `Add-on programmes in our ${name} department include ${list(d.addOnPrograms)}.`],
  ['dept-events', /\b(events?|fests?|programs conducted)\b/,
    (d, name) => d.signatureEvents && `Events of our ${name} department include ${list(d.signatureEvents.map((e) => e.replace(/ — /, ', the ')))}.`],
  ['dept-clubs', /\b(clubs?|societ(y|ies)|chapters?)\b/,
    (d, name) => d.clubs && `Clubs in our ${name} department: ${list(d.clubs)}.`],
];

// "Hinton Lab", "ROS lab": found by its own name, whichever department has it.
const LABS = facultyDirectory.flatMap((dept) => (departmentDetails[dept.key]?.labs || [])
  .filter((lab) => lab.focus && /^(turing|hinton|hamilton|si|flare|application development|network programming|systems internals|industrial robot) /i.test(lab.name))
  .map((lab) => ({ lab, dept, words: lab.name.toLowerCase().replace(/ (lab|laboratory|research lab)$/, '') })));
const namedLab = (q) => LABS.find(({ words }) => new RegExp(`\\b${words} (research )?labs?\\b`).test(q));

const NAMED = [
  [/\bquantum hackathon\b/, "Our Computer Science students won third prize in Kerala's First Quantum Hackathon in 2026."],
  [/\bsevana\b/, 'The Sevana Award is given by KTU, our university, for NSS work. Our NSS units won it in 2025.'],
  [/\bmedi ?nova\b/, 'MEDINOVA is the state-level B.Tech medical technology project competition held by our Electronics and Biomedical Engineering department.'],
  [/\bvid(h)?yuth?\b/, 'Vidyuth is an initiative of our Electrical and Electronics department that has brought electricity to more than 100 homes.'],
  [/\bmanavya\b/, 'Manavya is the HR conclave held by our Business School.'],
  [/\bsamavarthana\b/, 'Samavarthana is the convocation ceremony of our Business School.'],
  [/\bmechanicus\b/, 'MECHANICUS is the association of our Mechanical Engineering department.'],
  [/\bwom[ae]n'?s? (cell|empowerment|committee|safety)\b|\bempowerment cell\b/, 'Yes, our Women Empowerment Cell supports women students and staff through guest lectures, workshops and leadership programmes. Harassment complaints go to our Internal Complaints Committee, in confidence.'],
  [/\b(internal complaints?|icc)\b(?!.*\bcricket)/, 'Our Internal Complaints Committee handles harassment complaints confidentially. You can also ask at the reception desk for help reaching them.'],
  [/\bsc ?[/&-]? ?(and )?st (cell|committee)\b/, 'Our SC/ST Committee makes sure the campus is inclusive, resolves discrimination concerns, and guides SC and ST students on scholarships. Its email is scstcell@adishankara.ac.in.'],
  [/\b(student )?welfare (committee|convener|cell)\b/, 'Our Student Welfare Committee looks after student wellbeing and mentoring. Its convener is Ms. Akhila K from the Electrical and Electronics department.'],
];

const JOKES = [
  'Why did the robot go back to college? Its skills were getting a little rusty!',
  'Why was the maths book sad? It had too many problems!',
  'What is a robot\'s favourite snack? Computer chips!',
  'Why do programmers prefer dark mode? Because light attracts bugs!',
];

const CHAT = /[\s!.,?]*$/.source;
const re = (body) => new RegExp(`^(?:${body})${CHAT}`);

export function detailRules({ findDepartments: findNamed }) {
  // "seats in AI": the bare code means the department once a rule here is asking.
  const findDepartments = (q) => findNamed(q.replace(/\bai\b(?! (&|and|department))/, 'ai department'));
  const has = (pattern) => (q) => pattern.test(q);
  const say = (reply) => () => reply;
  const rule = (id, test, reply) => ({
    id, test: typeof test === 'function' ? test : has(test), respond: typeof reply === 'function' ? reply : say(reply),
  });

  const library = /\blibrary\b/;
  const hostel = /\b(hostel|warden|dorm\w*)\b/;
  const canteen = /\b(canteen|cafeteria)\b/;
  const time = /\b(time|times|timings?|hours?|open(s|ing)?|clos(e|es|ed|ing)|when)\b/;
  const gym = /\bgym(nasium)?\b|\bfitness cent/;

  return [
    // ---- small talk ----
    rule('how-are-you', (q) => re("(?:h+[ae]*l+o+w*|hi+|he+y+|hlo+|hai+)?[ ,]*(?:punch|there)?[ ,]*(?:how (?:are|r) (?:you|u)(?: doing| today)?|how'?s it going|what'?s up|wh?ats ?up|wassup|sup|sugamano|sukhamano)(?: punch)?").test(q),
      "I'm doing well, thank you! How can I help you?"),
    rule('greeting', (q) => re('(?:h+[ae]*l+o+w*|h+l+o+|hi+|he+y+a*|hai+|hey+|yo+|ho+la|greetings|namask?[ae]?ra?[ae]?m?|namaste|vanakkam|(?:good|gud) ?(?:morning|mrng|mor?ning|afternoon|noon|evening|eve|evng|day)|gm|ge)(?:[ ,]+(?:hi+|hello|punch|there|sir|friend|dear|robot|buddy|bro|all|everyone))*').test(q),
      "Hi, I'm Punch! Ask me about admissions, courses, departments, hostels, buses, placements or events, or ask me the way to a place on campus."),
    rule('bye', (q) => re("(?:ok(?:ay)?[ ,]+)?(?:bye+(?: ?bye)?|good ?bye|good ?night|see (?:you|u|ya)(?: (?:later|soon|again))?|tata|cya)(?: punch)?").test(q),
      'Bye! Thank you for visiting us. Have a lovely day!'),
    rule('praise', (q) => re("(?:(?:that'?s|you(?:'re| are)|this is|wow|very|so|oh)[ ,]*)*(?:nice|good|great|super|cool|awesome|excellent|amazing|wow|perfect|well done|good job|adipoli|kollam|poli)(?: (?:job|work|one|answer|robot|punch))?").test(q),
      "Glad to hear that! Is there anything else you'd like to know?"),
    rule('yes', (q) => re('yes|yeah|yep|sure').test(q), 'Go ahead, what would you like to know?'),
    rule('okay', (q) => re('ok(?:ay)?|k|hmm+|alright|fine|no|nope|nothing').test(q),
      "Okay! Ask me anytime if you need help with anything on campus."),
    rule('robot', /\bare you (a |an )?(real|human|robot|person|ai|machine|chat ?gpt|bot|alive)\b/,
      "I'm Punch, a robot receptionist built by our AI and Data Science students. I'm not a person, but I'm happy to help you."),
    rule('language', /\b(speak|talk|know|understand|reply|in) (to me )?(in )?(malayalam|hindi|tamil|manglish)\b|\bwhich languages?\b.*\byou\b|\b(malayalam|hindi|tamil) (ariy|speak|parayu)/,
      'I can speak only English for now. Please ask me in simple English, and our reception staff can help you in Malayalam.'),
    rule('where-am-i', /\bwhere am i\b|\bwhat (is this )?place( is this)?$|\bwhich college is this\b/,
      () => `You're at ${institution.name}, ASIET, in Mattoor, Kalady.`),

    // ---- things people need at a front desk ----
    rule('lost', /\b(i )?(lost|missing|forgot|misplaced|left)\b.*\b(phone|mobile|bag|wallet|purse|keys?|umbrella|watch|laptop|bottle|book|charger|earphones?|calculator)\b|\blost and found\b/,
      () => `Sorry to hear that. Please tell the reception desk, or call them on ${line('Reception Desk')}, and check where you last had it.`),
    rule('certificates', /\b(certificates?|bonafide|tc|transcripts?|id ?cards?|identity card|character certificate)\b(?!.*\b(library|course|add[- ]on)\b)/,
      () => `For ID cards and certificates, please ask at our Administrative Office, F-02, on the first floor of the Main Block. It is open ${institution.workingHours.replace(' · ', ', ')}, or call ${OFFICE}.`),
    rule('meet-staff', /\b(meet|see|talk to|speak to|appointment with|contact) (a |an |the |my |with )?(\w+ )?(teachers?|professors?|staff|tutor|sir|miss|faculty|principal|hod)\b(?!.*\b(number|phone|email)\b)/,
      () => `Please tell the reception desk who you would like to meet and they will help you, or call ${line('Reception Desk')}.`),
    rule('exams', (q) => /\b(exams?|examinations?|time ?table|results?|hall ?ticket|revaluation|supply|supplementary|internal marks?|syllabus)\b/.test(q)
      && !/\b(entrance|keam|gate|exam (cell|hall)|percentages?|manage|stress|prepare|tips|study for|performance|students)\b/.test(q)
      && !/\b(jee|neet|upsc|sslc|plus two)\b/.test(q),
    () => 'I don\'t have exam dates, timetables or results. KTU publishes them on its website and student portal, ktu.edu.in. For internal exams, please ask your department or our Exam Cell, CS-08, on the second floor of the Civil Block.'),
    rule('holiday', /\b(holiday|vacation|leave today|working (day|today)|class(es)? (today|tomorrow))\b/,
      () => `I don't have the holiday list. Our normal working days are Monday to Saturday, 8:50 AM to 4:00 PM. Please check with our college office on ${OFFICE}.`),
    rule('dress', /\b(dress code|uniform)\b/, () => `I don't have the dress code details. Please ask at our college office or call ${OFFICE}.`),
    rule('ragging', (q) => /\bragg(ing|ed)\b/.test(q) && !/\b(cell|committee|who|head|coordinator|helpline|number)\b/.test(q),
      () => `Ragging is strictly prohibited here. If it is happening to you or someone else, call the 24-hour helpline on ${helplines[0].value} or our Anti-Ragging Coordinator, Prof. Gomathy S, on ${helplines[1].value}.`),
    rule('principal-contact', (q) => /\bprincipal\b/.test(q) && /\b(phone|number|email|mail|contact|call)\b/.test(q),
      () => `You can reach our Principal, Dr. M. S. Murali, on ${line('Principal (direct)')} or at ${contact.principalEmail}.`),

    // ---- where is ... , for places the map does not have ----
    rule('which-lab', /^where is the labs?$/, 'Which lab do you mean? Please say its department too, for example "Where is the AI lab?"'),
    rule('unmapped-lab', (q) => /^where is the .+ labs?$/.test(q), (q) => {
      const dept = findDepartments(q)[0];
      return `${dept ? `The ${dept.name} labs are` : 'That lab is'} not marked on my map yet, so please ask at the reception desk for the way.`;
    }),
    rule('unmapped', (q) => WHERE.test(q) && UNMAPPED.some(([p]) => p.test(q)) && !/\b(bus|buses|website|apply|number)\b/.test(q),
      (q) => {
        const place = UNMAPPED.find(([p]) => p.test(q))[1];
        if (place === 'The Bank of Baroda branch') return 'We have a Bank of Baroda branch on campus, and its ATM is near the security gate. It is not marked on my map yet, so please ask at the reception desk for the way.';
        if (place === 'The reception desk') return `Reception is not marked on my map yet. Any staff member nearby can point you there, or call Reception on ${line('Reception Desk')}.`;
        return `${place} is not marked on my map yet, so please ask at the reception desk for the way.`;
      }),
    rule('parking', /\bparking\b/, "I don't have parking details yet. Please ask at the reception desk or the security gate."),

    // ---- library, hostel, canteen and other facilities ----
    rule('library-borrow', (q) => /\b(borrow|issue|take|lend|how many)\b.*\bbooks?\b/.test(q),
      'Students can borrow five books for two weeks, plus one book for a semester through the book bank scheme. You need your college identity card.'),
    rule('library-rules', (q) => library.test(q) && /\b(rules?|id|card|allowed|phone|mobile|food|without|fine|member\w*|outsiders?)\b/.test(q),
      'You need your college identity card to enter our library. Phones and food are not allowed inside, and a damaged book costs double its price.'),
    rule('library-sunday', (q) => library.test(q) && /\b(sundays?|saturdays?|holidays?|weekends?)\b/.test(q),
      () => `Our library's listed hours are 8:00 AM to 8:00 PM. I don't have separate weekend hours, so please check with our college office on ${OFFICE}.`),
    rule('library-time', (q) => library.test(q) && time.test(q),
      'Our Central Library is open from 8:00 AM to 8:00 PM.'),
    rule('library-digital', /\b(digital|online|e-?) ?(library|books?|resources|journals)\b|\blibrary\b.*\b(computers?|internet|seats?|big|print\w*|xerox|photocopy)\b/,
      'Our Central Library has a digital library, e-journals, internet browsing, an online catalogue and photocopying, with 120 seats across two floors. It is open 8:00 AM to 8:00 PM.'),
    rule('warden', /\bwardens?\b/, (q) => {
      const boys = `The Boys Hostel Chief Warden is Dr. Eldose K. K., ${helplines[2].value}.`;
      const girls = `The Ladies Hostel Chief Warden is Prof. Archana Aniyan, ${helplines[3].value}.`;
      if (/\b(boys?|gents|mens?)\b/.test(q)) return boys;
      return /\b(girls?|ladies|womens?)\b/.test(q) ? girls : `${boys} ${girls}`;
    }),
    rule('hostel-rules', (q) => hostel.test(q) && /\b(rules?|timings?|time|curfew|phones?|visitors?|guests?|parents?|strict|allowed)\b/.test(q),
      'Hostel rules: no phones after 8 PM, everyone must be present at roll call, leaving needs a register entry and written permission, and guests cannot stay overnight without permission. Ragging is strictly prohibited.'),
    rule('hostel-food', (q) => /\bmess\b/.test(q) || (hostel.test(q) && /\b(food|menu|eat|meals?)\b/.test(q)),
      'Our hostels have a mess with a dining area. I don\'t have the menu or reviews, so please ask the warden or a student who stays there.'),
    rule('hostel-join', (q) => hostel.test(q) && /\b(admissions?|apply|join|get|book|vacan\w+|available)\b/.test(q),
      () => `Yes, we have separate boys' and ladies' hostels on campus. For a hostel seat, please ask at our college office or call the Admissions Desk on ${ADMISSIONS_DESK}.`),
    rule('hostel-girls', (q) => hostel.test(q) && /\b(girls?|ladies|womens?|female)\b/.test(q) && !/\bboys?\b/.test(q),
      () => `Our ladies' hostel has room for more than 300 students, with AC and non-AC rooms, reading rooms on each floor, laundry, a mess, Wi-Fi and 24-hour security. Chief Warden: Prof. Archana Aniyan, ${helplines[3].value}.`),
    rule('hostel-boys', (q) => hostel.test(q) && /\b(boys?|gents|mens?|male)\b/.test(q),
      () => `Our boys' hostels have 340 seats: 150 for first-years and 190 for seniors, with Wi-Fi, reading rooms, a TV room, a gym and sports courts. Chief Warden: Dr. Eldose K. K., ${helplines[2].value}.`),
    rule('hostel-laundry', (q) => hostel.test(q) && /\blaundry\b/.test(q), "Our ladies' hostel has a laundry service. I don't have that detail for the boys' hostel, so please ask the warden."),
    rule('hostel-rooms', (q) => hostel.test(q) && /\b(ac|rooms?|facilit\w+|wi-?fi|laundry|sharing|safe|security)\b/.test(q),
      "Our ladies' hostel has AC and non-AC rooms for three, four or five people. The boys' hostel has rooms for four and some dormitories. Both have Wi-Fi, reading rooms, resident wardens and 24-hour security."),
    rule('canteen', (q) => (canteen.test(q) || /\b(food|lunch|breakfast|snacks?|tea|coffee|eat)\b.*\b(here|available|college|campus|get|have)\b|\bwhere can i (eat|get (some )?(food|tea|coffee|lunch|snacks))\b/.test(q)) && !/\bhostel\b/.test(q),
      'Our central canteen is open 8:00 AM to 5:30 PM and seats 500 people. It serves South Indian breakfast, lunch, snacks and drinks. For today\'s menu, please ask at the canteen.'),
    rule('bank', (q) => /\b(atm|bank of baroda|cash machine|withdraw (cash|money))\b/.test(q) || (/\bbank\b/.test(q) && (time.test(q) || /\b(there|campus|college|here|which)\b/.test(q))),
      'Yes, there is a Bank of Baroda branch on campus, open 10 AM to 2 PM and 2:30 to 3:30 PM on weekdays, and 10 AM to 1 PM on Saturdays. The 24-hour ATM is near the security gate.'),
    rule('wifi', /\bwi-?fi\b.*\b(here|available|campus|college|password|free|hostel|there)\b|\b(is there|do you have|does the|any|free|college|campus)\b.*\bwi-?fi\b|\binternet (facility|speed|available)\b/,
      'Yes, we have campus-wide Wi-Fi with about 150 access points, including the hostels, on a 1 Gbps line. Please ask at the reception desk about connecting.'),
    rule('gym-time', (q) => gym.test(q) && time.test(q), "I don't have the gym timings. Please ask at the reception desk."),
    rule('gym', gym, 'Yes, we have a modern gym with treadmills, cardio machines, weights and a multi-gym, along with the Adi Shankara Centre for Peace and Yoga.'),
    rule('pool', /\bswimming\b/, "I don't have a swimming pool on our facilities list. We do have a gym, a 200 metre track, football and cricket fields, and basketball, volleyball and badminton courts."),
    rule('sports', (q) => /\bsports?\b.*\b(facilit\w+|ground|court|available|here|there|have|college)\b|^sports?$|\b(is there|do you have|have you|any|the)\b.*\b(football|cricket|basket ?ball|volley ?ball|badminton|tennis|chess|play ?ground|athletic\w*)\b.*(\b(grounds?|courts?|fields?|here|team|facilit\w+)\b|$)|\b(play)\b.*\b(here|campus|college)\b/.test(q) && !/\b(world|ipl|india|win|won|title|champions?\w*|medal|prize|player)\b/.test(q),
      'We have a 200 metre athletics track, football and cricket fields, cricket nets, basketball, volleyball and badminton courts, table tennis, chess and a gym. A sports fest is held every year.'),
    rule('clinic', /\b(is there|do you have|any|have)\b.*\b(clinic|hospital|medical (room|facility|centre|center)|counsell?or)\b/,
      'Yes, we have a Wellness Clinic on the ground floor of the MBA Block, run with Little Flower Hospital, Angamaly, and a student counsellor on campus.'),
    rule('auditorium', /\b(auditorium|seminar halls?|conference halls?)\b/,
      'We have a 1,000-seat auditorium, a 500-seat air-conditioned seminar hall, an open-air stage, and 75-seat halls in the departments.'),
    rule('access', /\b(wheel ?chairs?|disab\w+|handicapped|divyang\w*|ramps?|lifts?|elevators?)\b(?!.*\bscholarship)/,
      'Our campus has ramps, handrails, elevators and accessible restrooms, plus assistive tools and counselling support. Our reception desk can help you get around.'),
    rule('infrastructure', (q) => /\binfrastructures?\b/.test(q) && (/\b(asiet|adi shankara|college|campus|here|your|good|facilit\w+)\b/.test(q) || q.split(/\s+/).length <= 3)
        && !/\b(what is (an? )?infrastructure|india|country|road|cloud|as a service|software)\b/.test(q),
      'Here is what we have: a 120-seat central library, a 1,000-seat auditorium, over 1,000 computers, campus-wide Wi-Fi, hostels, a canteen, a gym, sports grounds, and a solar plant with backup generators. Have a look around and judge for yourself!'),
    rule('facilities', /\b(what|which|all|college|campus|other|list)\b.*\bfacilit(y|ies)\b|^facilit(y|ies)$/,
      'On campus we have a central library, separate hostels, a canteen, a gym, sports grounds and courts, an auditorium, a Bank of Baroda branch and ATM, a Wellness Clinic, Wi-Fi and 30 college buses. Ask me about any of them.'),

    // ---- getting here ----
    rule('bus-time', (q) => /\bbus(es)?\b/.test(q) && /\b(time|times|timings?|schedule|when|what time|number|stops?|pass)\b/.test(q) && !/\b(from|nearest|near)\b/.test(q),
      () => `I don't have the bus timings or stop list. Please ask at our college office or call ${OFFICE}. The routes are under Campus Life, Transportation.`),
    rule('distance', (q) => (/\b(nearest|nearby|closest|how far|distance|near)\b/.test(q) && /\b(railway|train|station|airport|bus ?(stop|stand|station)|metro|town|city|college|campus|here|angamaly|kalady)\b/.test(q)
        && !/\b(sun|moon|earth|from [a-z]+ to (?!the college|college|asiet|here))/.test(q)),
    (q) => {
      if (/\bairport\b/.test(q)) return 'Cochin International Airport at Nedumbassery is the nearest, about 5 km from our campus.';
      if (/\brailway|train|\bstation\b(?<!bus station)|angamaly/.test(q)) return 'Angamaly is the nearest railway station, about 6 km from our campus.';
      return "We're about 1 km from the MC Road at Kalady, 6 km from Angamaly railway station and 5 km from Cochin International Airport.";
    }),
    rule('bus-count', (q) => /\bbus(es)?\b/.test(q) && /\bhow many\b/.test(q), 'We run 30 college buses, used by about 60% of our commuting students.'),

    // ---- placements ----
    rule('placement-companies', (q) => /^(is|did|has|will) (htc|muthoot|codeyoung|valeo|mitsuba|yazaki|ashok leyland)\b.*\b(come|coming|came|visit\w*|here)\b/.test(q) || /\b(compan(y|ies)|recruiters?)\b.*\b(come|came|visit\w*|placements?|recruit\w*|hire|here|college|year)\b|\b(which|what|top) (compan(y|ies)|recruiters?)( (are|do|does|did|will))?( you| there| here)?( (have|get))?$/.test(q.replace(/[?.\s]+$/, ''))
        || /\b(did|does|has|will|is)\b.*\b(come|coming|visit\w*|recruit\w*|hir(e|ing))\b.*\b(college|campus|asiet|here|placements?)\b/.test(q),
    (q) => {
      const named = placement.drives.find((d) => d.company.toLowerCase().split(/[^a-z]+/).some((w) => w.length > 2 && !['group', 'placement', 'drive', 'global', 'services', 'ltd', 'india', 'power', 'technologies'].includes(w) && new RegExp(`\\b${w}\\b`).test(q)));
      if (named) return `Yes, ${named.company} held a placement drive here on ${named.date}, for ${named.eligible}.`;
      return `Recent placement drives here include ${list(placement.drives.map((d) => d.company.replace(/^Group Placement Drive \((.*)\)$/, '$1').replace(/ · /g, ', ')))}. For other companies, call our Placement Cell on ${placement.mobile}.`;
    }),
    rule('placement-figures', (q) => (/\b(package|salary|lpa|ctc)\b/.test(q) && (/\b(highest|average|lowest|maximum|minimum|placements?|college|here)\b/.test(q)) && !/\b(engineers?|doctors?|developers?|google|in india|country|world|for a|python|manager|of an?)\b/.test(q))
        || (/\bplacements?\b/.test(q) && /\b(percent\w*|rate|record|statistics|stats|how many|good|number of students)\b/.test(q)),
    () => `I don't have verified package or placement percentage figures. Please ask our Placement Cell, on ${placement.mobile} or ${placement.email}.`),
    rule('placement-contact', (q) => /\bplacements?\b/.test(q) && /\b(officer|contact|number|phone|email|who|head|dean|in[- ]?charge)\b/.test(q),
      () => `Our Dean of Training and Placement is ${placement.team[0].name}. You can reach the Placement Cell on ${placement.mobile} or at ${placement.email}.`),
    rule('internship', /\binternships?\b.*\b(here|college|provide|get|available|students?|opportunit\w+|offer)\b|\b(is|are|any|do you|does the college)\b.*\binternships?\b|^internships?$/,
      () => `Our IIPC industry cell works on internships and live projects with companies. For current openings, ask your department or call the Placement Cell on ${placement.mobile}.`),

    // ---- the college itself ----
    rule('college-type', /\b(government|govt|private|aided|self[- ]financ\w+|autonomous|deemed)\b.*\b(college|institut\w+|university|or)\b|\b(college|this|it|asiet)\b.*\b(government|govt|private|autonomous|deemed)\b/,
      (q) => (/\bautonomous\b/.test(q)
        ? "We're affiliated to KTU, APJ Abdul Kalam Technological University, and follow its syllabus and exams. I have no record of autonomous status, so please confirm with our college office."
        : "We're a private self-financing college run by the Adi Sankara Trust, approved by AICTE and affiliated to KTU.")),
    rule('university', /\b(which|what) university\b|\buniversity\b.*\b(affiliat\w+|under)\b|\b(affiliat\w+ (to|with)|under ktu|under which)\b/,
      () => "We're affiliated to KTU, APJ Abdul Kalam Technological University, and approved by AICTE."),
    rule('good-college', /^(is|how good is) (this|the|your|asiet|adi shankara)( college)?( an?| the)? ?(really )?(good|best|worth)\b|\bhow is (this|the|your) college\b|\bis (this|asiet) an? (good|nice) college\b|^(asiet|adi shankara|this college|your college|the college)( college)? (is|has|have) (the |an? |very |really )*(good|best|nice|great|excellent)( college| faculty| teachers)?[\s.!?]*$/,
      () => "I'm biased, but here are the facts: we hold a NAAC 'A' grade, five of our B.Tech courses are NBA accredited, and KIRF 2025 ranked us 7th among self-financing engineering colleges in Kerala. Do visit our departments and talk to students too."),
    rule('founded', (q) => /\b(when|which year|what year|how old)\b.*\b(started|established|founded|begin|began|old|built|start|opened)\b/.test(q) && (/\b(college|asiet|institut\w+|campus|this|you|department|dept)\b/.test(q) || findDepartments(q).length > 0),
      (q) => {
        const dept = findDepartments(q)[0];
        if (!dept) return `Our college was founded on ${institution.establishedDate} by the ${institution.trust}.`;
        const year = departmentDetails[dept.key]?.established;
        return year ? `Our ${dept.name} department was started in ${year}.` : `I don't have the year our ${dept.name} department started. The college was founded in 2001.`;
      }),
    rule('founder', /\b(founder|founded by|who (founded|started|owns|established)|owner|run by)\b.*\b(college|asiet|institut\w+|this)\b|\b(college|asiet)('s)? (founder|owner)\b/,
      () => `Our college was founded in 2001 by the ${institution.trust}. ${'Sri K. Anand is the Managing Trustee.'}`),
    rule('vision', /\b(vision|mission|motto)\b(?!.*\b(computer|space|moon|mars|nasa|isro)\b)/,
      (q) => (/\bmission\b/.test(q) && !/\bvision\b/.test(q) ? `Our mission: ${institution.mission.join(' ')}` : `Our vision: ${institution.vision}`)),
    rule('website', /\b(website|web ?site|web address)\b(?!.*\b(make|build|create|design)\b)/,
      (q) => (/\badmissions?|apply\b/.test(q) ? `The admissions website is ${admissions.portal}.` : `Our website is ${institution.website}.`)),
    rule('naac', (q) => /\bnaac\b/.test(q) && !/\bcoordinator|who\b/.test(q), "We hold a NAAC 'A' grade, from our first accreditation cycle."),
    rule('ranking', (q) => /\b(college|asiet|your|kirf|nirf|this)\b.*\brank(ing|ed|s)?\b|\brank(ing)? of (the |this |your )?(college|asiet)\b|\bkirf\b|^ranking$/.test(q) && !/\bkeam\b/.test(q),
      'In the Kerala Institutional Ranking Framework, KIRF 2025, we are 7th among self-financing colleges and 14th among all engineering colleges in Kerala.'),
    rule('email', (q) => /\be-?mails?\b/.test(q) && /\b(college|asiet|your|office|id|address)\b/.test(q) && !/\b(write|draft|placements?|principal|admissions?|how)\b/.test(q),
      () => `Our email address is ${contact.email}.`),
    rule('nba-courses', /\bnba\b.*\b(courses?|branch\w*|departments?|accredit\w*|which)\b|\bwhich\b.*\bnba\b/,
      'Our Civil, CSE, ECE, EEE and Mechanical B.Tech courses are NBA accredited, valid till 31 December 2028.'),
    rule('saturday', (q) => /\b(saturdays?|sundays?|weekends?)\b/.test(q) && /\b(college|office|open|working|class(es)?|campus)\b/.test(q),
      (q) => (/\bsundays?\b/.test(q) ? 'We are normally closed on Sundays. Our working days are Monday to Saturday, 8:50 AM to 4:00 PM.' : 'Yes, Saturday is a working day. We are open Monday to Saturday, 8:50 AM to 4:00 PM.')),
    rule('iedc', /\biedc\b/, () => `IEDC is Kerala Startup Mission's Innovation and Entrepreneurship Centre on our campus. ${innovationCenters[0].highlights[2].replace(/^Runs/, 'It runs')}, and has a co-working space for student startups.`),
    rule('tbi', /\btbi\b|\bincubat\w+|\bstart ?ups?\b.*\b(support|help|here|college|you|students?)\b|\b(support|help|do you|does (the|this|your) college)\b.*\bstart ?ups?\b/,
      'Yes, we support startups. Our IEDC helps students try out ideas, and our TBI, a Technology Business Incubator, has incubated 10 alumni startups with seed support of up to ₹5 lakhs.'),
    rule('fablab', /\bfab ?lab\b/, 'Our Fab Lab is a 1,365 square foot digital fabrication lab for designing and building prototypes, open to students, faculty, alumni and outside innovators.'),
    rule('scholarship-who', (q) => /\b(scholarships?|e-?grantz?|freeships?)\b/.test(q) && /\b(sc|st|obc|girls?|women|minorit\w+|reserv\w+|fisher\w+|e-?grantz?|income|poor)\b/.test(q),
      () => `Our students have received e-Grantz, Fisheries e-Grantz, lower income grants, AICTE Pragati for girl students, and Merit-cum-Means for minorities. Our SC/ST Committee also guides students. Please ask at our college office, ${OFFICE}.`),
    rule('college-day', /\b(college day|annual day|sports day|freshers\w*|convocation|onam celebration)\b/,
      "I don't have that date. Please check Events on the home screen, or ask at the reception desk."),

    // ---- about the name we carry ----
    // Fixed on purpose: the small model called him a Vaishnava saint.
    rule('shankara', (q) => /\b(sh?ankara ?charya|sh?ankara|advaita)\b/.test(q) && /\b(who|about|tell|what is|life|born|philosoph\w*|saint|teach\w*|advaita)\b/.test(q)
        && !/\b(college|institute|asiet|campus|where|app|money|award|project)\b/.test(q),
      'Adi Shankaracharya was the great philosopher of Advaita Vedanta, born right here in Kalady. Our college is named after him and carries forward his legacy, with the blessings of the Jagadgurus of the Sringeri Sharada Peetham.'),
    rule('joke', /\b(tell|say|know|another|one more)\b.*\bjokes?\b|^jokes?$/, () => JOKES[Math.floor(Math.random() * JOKES.length)]),

    rule('general-fact', (q) => !!generalFact(q), (q) => generalFact(q)),

    // ---- our own events, projects and committees ----
    rule('named-lab', (q) => !!namedLab(q), (q) => {
      const { lab, dept } = namedLab(q);
      return `The ${lab.name} is in our ${dept.name} department. It is for ${lab.focus}.`;
    }),
    rule('named-event', (q) => NAMED.some(([p]) => p.test(q)), (q) => NAMED.find(([p]) => p.test(q))[1]),
    rule('power', /\b(power (backup|cut|failure)|generators?)\b.*\b(college|here|campus|there|have|is)\b|\b(is there|do you have|have|college)\b.*\b(power backup|generators?|solar (power|plant|panels?))\b/,
      'Yes. We have two diesel generators, a solar power plant on campus, and UPS backup in all the labs.'),
    rule('meity-grant', /\bmeity\b/, "We won a research grant of Rs 2.98 crore from MeitY, the Government of India's electronics and IT ministry, together with CMET Thrissur."),
    rule('coordinator', (q) => /\bcoordinators?\b/.test(q) && findDepartments(q).length > 0 && !/\bragging\b/.test(q), (q) => {
      const dept = findDepartments(q)[0];
      const all = departmentDetails[dept.key]?.coordinators || [];
      const asked = all.filter((c) => c.role.toLowerCase().split(' ').some((w) => w !== 'coordinator' && q.includes(w)));
      const show = asked.length ? asked : all;
      return show.length ? `${show.map((c) => `${c.name} is the ${c.role} of our ${dept.name} department`).join('. ')}.`
        : `I don't have the coordinators of our ${dept.name} department. Please ask at the department office.`;
    }),
    ...DEPARTMENT_FACTS.map(([id, ask, reply]) => rule(id, (q) => ask.test(q) && findDepartments(q).length === 1
        && !/\b(what is|scope|better|vs|difference|how to|admissions?|join)\b/.test(q),
    (q) => {
      const dept = findDepartments(q)[0];
      return reply(departmentDetails[dept.key] || {}, dept.name, dept.key)
        || `I don't have that detail for our ${dept.name} department. Please ask at the department, or look under Academics & Programs on the home screen.`;
    })),

    // ---- courses and departments ----
    rule('admission-help', (q) => re('(?:what |which )?documents? (?:are |is )?(?:needed|required|should i bring)').test(q) || /\b(documents?|certificates? needed|papers)\b.*\b(admissions?|apply|join|btech|mtech|mba|mca)\b|\b(admissions?|apply)\b.*\bdocuments?\b/.test(q),
      () => `I don't have the document list. Please ask our Admissions Desk on ${ADMISSIONS_DESK}, or visit the Administrative Office, F-02, in the Main Block.`),
    rule('admission-dates', (q) => (/\b(last date|dead ?line|closing date|start\w*|begin\w*|open|when|dates?|over|closed)\b/.test(q) && /\b(admissions?|apply|application|counsell?ing)\b/.test(q)) || re('(?:what is |when is )?(?:the )?(?:last date|dead ?line)').test(q),
      () => `I don't have the current admission dates. Please check ${admissions.portal} or call our Admissions Desk on ${ADMISSIONS_DESK}.`),
    rule('lateral', /\b(lateral|let admission|diploma)\b/,
      () => `I don't have details about lateral entry or diploma admission. Please call our Admissions Desk on ${ADMISSIONS_DESK}.`),
    rule('admission-contact', (q) => /\badmissions?\b/.test(q) && /\b(number|phone|call|contact|desk|email)\b/.test(q),
      () => `Admissions Desk: ${ADMISSIONS_DESK}. UG Admissions: ${line('UG Admissions')}. PG Admissions: ${line('PG Admissions')}.`),
    rule('medical-courses', (q) => /\b(medical|medicine|mbbs|nursing|paramedical|doctor)\b/.test(q) && /\b(courses?|degrees?|admissions?|seats?|branch(es)?|study|join|mbbs)\b/.test(q)
        && !/\b(what is|scope|better|how to become|neet|fees?)\b/.test(q),
      "We don't offer medical courses such as MBBS or nursing. The closest we have is B.Tech in Electronics & Biomedical Engineering, which is about medical equipment and technology, with 60 seats a year."),
    rule('not-offered', (q) => OFFERED.test(q) && UNLISTED.some(([p]) => p.test(q)) && !/\b(after|completed|finished|passed|with|have done|graduate)\b/.test(q),
      (q) => `We don't offer ${UNLISTED.find(([p]) => p.test(q))[1]}. We have nine B.Tech courses, three M.Tech courses, MBA, MCA and PhD. Ask me "what courses do you offer" for the list.`),
    rule('seats', (q) => /\b(seats?|intake|strength of (the )?(class|batch))\b/.test(q) && !/\b(get (a )?seat|auditorium|library|hostel|canteen|bus|car|parliament|assembly|nri|management)\b/.test(q)
        && (/\b(how many|number|total|intake|count|each|available|for|in)\b/.test(q)) && (findDepartments(q).length > 0 || /\b(btech|mtech|mba|mca|branch(es)?|course|departments?|college|here|each|total)\b/.test(q)),
    (q) => seatsReply(q, findDepartments(q))),
    rule('age', /\bage limit\b|\b(minimum|maximum) age\b/,
      () => `For 2026 B.Tech admission, applicants had to be 17 by 31 December 2026. For the coming year, please check with our Admissions Desk on ${ADMISSIONS_DESK}.`),
    rule('rank', (q) => /\b(rank|cut ?off)\b/.test(q) && (/\b(needed|required|last|keam|admission|cut ?off|get|closing)\b/.test(q)) && !/\b(ranking|kirf|nirf)\b/.test(q),
      () => `I don't have last year's closing ranks. B.Tech merit seats go by KEAM rank through the Kerala government allotment, so please ask our Admissions Desk on ${ADMISSIONS_DESK}.`),
    rule('mba-spec', (q) => /\bmba\b/.test(q) && /\b(speciali[sz]ations?|streams?|subjects?|branches|electives?)\b/.test(q),
      'Our MBA offers Finance, Human Resource Management, Marketing and Operations Management, with add-on courses such as Business Analytics and Digital Marketing.'),
    {
      id: 'course-admission',
      test: (q, ctx) => {
        if (NOT_A_COURSE.test(q) || /\b(scope|better|salary|vs|versus|difference|future|career)\b/.test(q)) return false;
        const course = courseIn(q, findDepartments(q));
        if (course && (JOINING.test(q) || ENTRANCE.test(q))) return true;
        // "MBA" or "what about MCA?" straight after an admission answer.
        return Boolean(course) && ctx?.lastTopic === 'course-admission' && q.split(/\s+/).length <= 5
          && !/\b(hod|labs?|faculty|who|where|seats?|tell)\b/.test(q);
      },
      respond: (q) => HOW_TO_JOIN[courseIn(q, findDepartments(q))](q),
    },
    {
      // Any other admission question. Not when the word is only passing by.
      id: 'course-admission',
      test: (q) => /\badmissions?\b/.test(q) || (/\b(how|where|can|want|like)\b.*\b(apply|join|enrol\w*)\b/.test(q) && (/\b(college|here|asiet|course|this)\b/.test(q) || q.split(/\s+/).length <= 6) && !NOT_A_COURSE.test(q)),
      respond: () => HOW_TO_JOIN.any(),
    },
    rule('mtech-courses', (q) => /\bmtech\b/.test(q) && !/\b(worth|why|what is|difference|vs|better|scope|fees?)\b/.test(q),
      () => `Our M.Tech courses are ${list(programs.pg.map((p) => p.name))}, with 18 seats each. Ask me how to join if you're interested.`),
    rule('labs', (q) => /\b(labs?|laborator(y|ies))\b/.test(q) && findDepartments(q).length > 0,
      (q) => {
        const dept = findDepartments(q)[0];
        const labs = departmentDetails[dept.key]?.labs || [];
        if (!labs.length) return `I don't have a lab list for our ${dept.name} department.`;
        const detail = dept.key === 'R&A' ? ' The Industrial Robot Lab has a KUKA six-axis robot.' : '';
        return `Our ${dept.name} labs are: ${list(labs.map((l) => l.name || l))}.${detail}`;
      }),
    rule('faculty-count', (q) => /\b(how many|number of|strength of|total)\b.*\b(teachers?|faculty|faculties|professors?|staff)\b/.test(q),
      (q) => {
        const dept = findDepartments(q)[0];
        if (dept) return `Our ${dept.name} department has ${dept.members.length} faculty members, headed by ${dept.hod}.`;
        return `Our faculty list has ${facultyDirectory.reduce((n, d) => n + d.members.length, 0)} teachers across ${facultyDirectory.length} departments. You'll find them under Academics & Programs.`;
      }),
    rule('department-count', /\bhow many\b.*\b(departments?|branch(es)?)\b/,
      () => `We have ${facultyDirectory.length} departments: ${list(facultyDirectory.map((d) => d.name))}.`),
    rule('course-list', (q) => /\b(courses?|programmes?|programs?|branch(es)?|degrees?)\b/.test(q) && !findDepartments(q).length
        && !/\bphd\b/.test(q) && (/\b(offer\w*|available|have|here|college|which|list|all|provide|btech|there)\b/.test(q) || q.split(/\s+/).length <= 2) && !/\b(python|online|coursera|coding|learn|best|free|nba|add[- ]on|computer program)\b/.test(q),
    () => `We offer B.Tech in ${list(programs.ug.map((p) => p.name))}. We also have M.Tech, MBA, MCA and PhD programmes.`),
    rule('department-about', (q) => {
      const depts = findDepartments(q);
      if (depts.length !== 1) return false;
      const named = /\b(department|dept|branch)\b/.test(q);
      const code = /\b(cse|ece|eee|ebe|mba|mca|(mechanical|civil|electrical)(?! engineer))\b/.test(q);
      if (/\b(what is|scope|better|vs|difference|future|salary|career|why|history|robotics law)\b/.test(q)) return false;
      return (ABOUT.test(q) && (named || code)) || (named && q.split(/\s+/).length <= 3);
    }, (q) => departmentReply(findDepartments(q)[0])),
    rule('course-offered', (q) => {
      const depts = findDepartments(q);
      return depts.length === 1 && /\b((do|does) (you|this|the|your|asiet)( college)? (have|offer|provide|teach)|(is|are) there|available|you offer)\b/.test(q)
        && !/\b(teacher|professor|hod|event|scholarship|jobs?|fest)\b/.test(q) && q.split(/\s+/).length <= 10;
    }, (q) => {
      const dept = findDepartments(q)[0];
      if (dept.key === 'MBA') return 'Yes, we offer a two-year MBA with Finance, Human Resources, Marketing and Operations. Ask me how to join if you\'re interested.';
      if (dept.key === 'MCA') return 'Yes, we offer a two-year MCA with 60 seats. Ask me how to join if you\'re interested.';
      return `Yes, we do. ${seatsReply(q, [dept])}`;
    }),
  ];
}

