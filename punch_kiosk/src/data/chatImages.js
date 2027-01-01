// Photos shown under a chat answer. Only when the answer is clearly about the
// thing in the photo: a wrong photo is as bad as a wrong answer.
import { facilities, innovationCenters, clubDetails, ieee, socialServiceDetails, leadership, placement, facultyDirectory, institution, events } from './asietContent.js';
import { PROGRAM_PHOTOS } from './photos.js';
import { workOf } from './departmentWork.js';
import { brahma, ashwamedha, editionIn } from './festivals.js';

const MAX = 3;

// Small talk, helplines, figures and offers have nothing to show.
const NO_PHOTO = /^(safety|emergency|ragging|anti-ragging|grievance|did-you-mean|unclear|correction|greeting|how-are-you|bye|okay|yes|thanks|praise|joke|help|language|general-fact|clock|math|fees|website|email|not-offered|medical-courses|founded|holiday|lost|certificates|from-place|scholarship|scholarship-who)$/;
const ABOUT_PEOPLE = /^(hod|person|principal|principal-contact|placement-contact|founder)$/;
const ABOUT_DEPARTMENT = /^(department-about|course-offered|labs|unmapped)$/;

const byKey = (list, key) => list.find((x) => x.key === key);
const ofItem = (item) => (item ? [...new Set([item.cover, ...(item.gallery || [])].filter(Boolean))].map((src) => ({ src, label: item.label })) : []);

const PLACES = [
  [/\blibrary\b/, byKey(facilities, 'library')],
  // The hostel photos are of the boys hostel.
  [/\b(girls?|ladies|womens?)\b.*\bhostels?\b/, null],
  [/\b(hostels?|warden)\b/, { ...byKey(facilities, 'hostel'), label: 'Hostel' }],
  [/\b(canteen|food|cafeteria)\b/, byKey(facilities, 'canteen')],
  [/\b(gym|fitness)\b/, byKey(facilities, 'fitness')],
  [/\bauditorium\b/, { label: 'Auditorium', cover: '/assets/campus/central/01.png' }],
  [/\b(sports|ground)\b/, { label: 'Sports ground', cover: '/assets/campus/central/02.jpg' }],
  [/\b(bank|atm)\b/, byKey(facilities, 'bank')],
  [/\bbus(es)?\b(?! stop)/, byKey(facilities, 'transport')],
  [/\b(clinic|wellness)\b/, byKey(facilities, 'wellness')],
  [/\biedc\b/, byKey(innovationCenters, 'iedc')],
  [/\b(tbi|incubat\w+)\b/, byKey(innovationCenters, 'tbi')],
  [/\bfab ?lab\b/, byKey(innovationCenters, 'fablab')],
  [/\bieee\b/, ieee],
  [/\bnss\b/, byKey(socialServiceDetails, 'nss')],
  ...clubDetails.filter((c) => c.key !== 'ieee').map((c) => [new RegExp(`\\b${c.label.toLowerCase().replace(/ club$/, '').replace(/[^a-z ]+/g, '.*')}\\b${/ Club$/.test(c.label) ? '.*\\bclub\\b' : ''}`), c]),
];

const people = [...leadership, ...placement.team, ...facultyDirectory.flatMap((d) => d.members)].filter((p) => p.photo);
const bare = (name) => name.replace(/^(dr|prof|sri|mr|ms|mrs)\.? /i, '');

function peopleIn(reply) {
  const found = new Map();
  for (const p of people) if (reply.includes(bare(p.name))) found.set(bare(p.name), { src: p.photo, label: p.name, person: true });
  return [...found.values()];
}

const dept = { ...PROGRAM_PHOTOS.ug, AIDS: PROGRAM_PHOTOS.ug.AI, ...PROGRAM_PHOTOS.business };
const some = (editions) => editions.map(([year, at]) => ({ ...brahma.editions.find((e) => e.year === year).photos[at], label: `Brahma ${year}` }));

function festPhotos(q) {
  if (/\bashwamedha\b/.test(q)) return (editionIn(ashwamedha, q) || ashwamedha.editions[0]).photos;
  if (!/\bbrahma\b/.test(q)) return null;
  const edition = editionIn(brahma, q);
  return edition ? edition.photos.map((p) => ({ ...p, label: `${p.label}, ${edition.year}` })) : some([['2026', 0], ['2025', 0], ['2024', 0]]);
}

/** Photos for an answer: [{ src, label, person? }], empty when none fits. */
export function imagesFor(question, { rule, reply = '', departments = [] } = {}) {
  const q = question.toLowerCase();
  if (rule && NO_PHOTO.test(rule)) return [];
  // The model also answers "what is a bank": that is not about ours.
  if (!rule && !/\b(you|your|our|here|college|campus|asiet|adi shankara|where)\b/.test(q)) return [];
  const pick = () => {
    if (ABOUT_PEOPLE.test(rule)) {
      const who = peopleIn(reply);
      return who.length <= MAX ? who : [];
    }
    if (rule === 'fest-named') return festPhotos(q) || [];
    if (rule === 'fest-list') return [...some([['2026', 0], ['2025', 0]]), { ...ashwamedha.editions[0].photos[0], label: 'Ashwamedha' }];
    if (rule === 'events') return events.filter((e) => e.image && reply.includes(e.title)).map((e) => ({ src: e.image, label: e.title }));
    const work = { 'dept-achievements': 'achievements', 'dept-projects': 'projects' }[rule];
    if (work && departments.length === 1) {
      return workOf(departments[0].key)[work].slice(0, 4).filter((w) => w.image).map((w) => ({ src: w.image, label: w.title }));
    }
    if (ABOUT_DEPARTMENT.test(rule) && departments.length === 1 && dept[departments[0].key]) {
      return [{ src: dept[departments[0].key], label: departments[0].name }];
    }
    const place = PLACES.find(([re]) => re.test(q));
    if (place) return ofItem(place[1]);
    if (/^(location|infrastructure|good-college)$/.test(rule)) return [{ src: institution.image || '/assets/about/campus.jpg', label: 'Our campus' }];
    return [];
  };
  return pick().slice(0, MAX);
}
