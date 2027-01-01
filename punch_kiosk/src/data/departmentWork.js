// What each department's students have won and built, newest first. Shown with
// photos in the department's page (DepartmentProfile.jsx) and used by the chat.
//
// Every item is from the college website: the department's own page and photo
// gallery, or the monthly newsletters. Nothing here is estimated. A date is left
// out where the college gives none. Basic Sciences has nothing published.
import { departmentDetails } from './asietContent.js';

const at = (path) => `/assets/department-work/${path}.jpg`;

// Won by mixed teams, so these appear under each winner's department.
const ilead = {
  title: 'Second prize, ILEAD 2026', date: '2026', image: '/assets/events/card/ilead-2026.jpg',
  detail: '₹1,00,000 at LEAD College, won by a team from five departments.',
};
const sign2soundThird = {
  title: 'Third prize, SIGN2SOUND', date: 'June 2026', image: at('cse/sign2sound-2026'),
  detail: '₹70,000 for turning sign language into speech. A CSE and Biomedical team.',
};
const hackMBits = {
  title: "First place, Hack M BITS hackathon", date: 'September 2025', image: at('eee/hack-m-bits-2025'),
  detail: 'Team Cenit Labs, with students of EEE and CSE, at MBITS Kothamangalam.',
};
const environmentDay = { title: 'Idea pitching, World Environment Day', date: 'June 2025', image: at('ce/environment-day-2025') };

export const departmentWork = {
  CE: {
    achievements: [
      { title: 'Best Civil Project, SRISHTI 2025', date: 'February 2025', image: at('ce/geosense-2025'), detail: 'GeoSense, a smart system that warns of landslides, won ₹12,000 at this national exhibition.' },
      { title: 'C-Prize Scholarship', date: 'February 2026', image: at('ce/c-prize-2026'), detail: 'Awarded to a final year student by NACTET and Armstech Engineers.' },
      { ...environmentDay, title: 'Second prize, idea pitching', detail: 'For a green idea, on World Environment Day.' },
      { title: 'Second prize, Archivia', date: 'March 2025', image: at('ce/archivia-2025'), detail: 'Two second year students at Brahma 2025.' },
      { title: 'Design patent: construction safety helmet', date: 'September 2024', detail: 'A multipurpose helmet by Dr. A. N. Swaminathen.' },
    ],
    projects: [
      { title: "Civil Medha '26 project expo", date: 'March 2026', image: at('ce/civil-medha-2026'), detail: 'Final year projects with their working models.' },
      { title: "Civil Medha '25 project expo", date: '2025', image: at('ce/civil-medha-2025'), detail: 'Students explain their models to visitors.' },
    ],
  },
  CSE: {
    achievements: [
      { title: "Third prize, Kerala's First Quantum Hackathon", date: 'September 2026', image: at('cse/quantum-2026'), detail: 'Won by a team of four at the IEDC Summit 2026.', covers: /Quantum Hackathon/ },
      { title: 'First prize, Design2Hack', date: 'September 2026', image: at('cse/design2hack-2026'), detail: 'Team Nexus won this 24-hour design hackathon.' },
      { ...ilead },
      { ...sign2soundThird },
      { title: "KTU Women's Chess Team", date: 'October 2026', image: at('cse/chess-2026'), detail: 'A CSE student was selected for the second year in a row.' },
      { ...hackMBits },
    ],
    projects: [
      { title: 'Interactive Humanoid Robot', detail: "Recognised at the ASPREN'26 project exhibition. Its guide, Dr. Ramani Bai V, won Best Project Guide." },
      { title: 'Smart Cane', detail: 'Finds objects and guides visually impaired people indoors, using AI.' },
      { title: 'LIVESIGN', detail: 'Turns speech into sign language with animated avatars.' },
      { title: 'AURA', detail: 'Adaptive user recognition and automation.' },
    ],
  },
  AIDS: {
    achievements: [
      { title: 'Second prize, SIGN2SOUND', date: '2026', image: '/assets/events/card/sign2sound-2026.jpg', detail: '₹1.05 lakh for turning sign language into speech.' },
      { title: 'Best Idea, Code4Campus', date: 'October 2025', image: at('aids/printer-2025'), detail: 'For a remote printer management system.' },
      { title: "Top 6, HackQuest '25", date: 'October 2025', image: at('aids/hackquest-2025'), detail: 'Team Mission404, among 55 teams from across India.' },
      { title: 'Player of the Tournament, Clash of Minds', date: 'October 2025', image: at('aids/clash-of-minds-2025'), detail: 'At VISAT Engineering College.' },
    ],
    projects: [
      { title: 'Campus Bites', date: 'October 2025', image: at('aids/campus-bites-2025'), detail: 'Smart food ordering for the campus. Winner of Code4Campus.' },
      { title: 'CEREBROMARK', date: 'October 2025', image: at('aids/cerebromark-2025'), detail: 'Takes attendance by face recognition. Best Use of Tech at Code4Campus.' },
    ],
  },
  ECE: {
    achievements: [
      { title: 'Research grant from the Ministry of Electronics and IT', date: 'August 2023', image: at('ece/meity-grant-2023'), detail: 'Given to our college together with C-MET Thrissur.' },
      { title: 'PTA Awards', date: 'October 2024', image: at('ece/pta-award-2024'), detail: 'Students honoured by the Parent Teacher Association.' },
      { title: "Second prize, ENGINEX '25 project expo", date: 'March 2025' },
      { title: 'Kerala Startup Mission Idea Grant, top 36', date: 'July 2024', detail: 'Chosen from about 800 teams, for Intelligent Resource Consumption Systems.' },
      { title: 'Biotechnology Ignition Grant', date: 'March 2021', detail: 'The only team selected from Kerala, out of about 1000 entries.' },
      { title: 'Special Jury Award, Reboot Kerala', date: 'March 2020', detail: 'For the water project Dam+91.' },
    ],
    projects: [
      { title: "Aavishkaar '25 project exhibition", date: 'March 2025', image: at('ece/aavishkaar-2025'), detail: 'Final year students demonstrate their projects.' },
      { title: "Aavishkar '24 project exhibition", date: 'May 2024', image: at('ece/aavishkar-2024'), detail: 'Final year projects, with the Institution of Engineers.' },
      { title: 'Mixer design for satellite navigation', detail: "Second prize at SRISHTI '22." },
      { title: 'MED-MATE', detail: 'Selected for KTU student project funding in 2022.' },
    ],
  },
  EEE: {
    achievements: [
      { title: 'Winners, International Design Competition', date: '2024', image: at('eee/design-competition-2024'), detail: 'Prize of ₹1,00,000, by CADD Centre.' },
      { ...hackMBits },
      { ...ilead },
      { title: 'IEEE Humanitarian Award', date: '2024', image: at('eee/healthcare-assistant-2024'), detail: 'From the IEEE Industry Applications Society. Our second year in a row.' },
    ],
    projects: [
      { title: 'AI and IoT Healthcare Assistant', date: '2024', image: at('eee/healthcare-assistant-2024'), detail: 'The project that won the 2024 IEEE Humanitarian Award.' },
      { title: 'Bird-scaring drone', date: '2023', image: at('eee/uav-bird-2023'), detail: 'Guards fields using sound we cannot hear. Won the 2023 IEEE Humanitarian Program.' },
      { title: 'Smart Solar Flower' },
      { title: 'AI based Smart Energy Meter' },
      { title: 'Smart battery management', detail: 'With better fire safety and battery health monitoring.' },
      { title: 'Low cost HHO generator', detail: 'Made with recycled material.' },
    ],
  },
  EBE: {
    achievements: [
      { ...sign2soundThird },
      { ...ilead },
      { title: 'First runner-up, Global Ideathon', date: 'September 2024', image: at('ebe/ideathon-2024'), detail: '₹20,000, won at Le Méridien, Kochi.' },
      { ...environmentDay, title: 'First prize, idea pitching', detail: 'On World Environment Day.' },
      { title: 'Best Model Award', date: 'January 2025', detail: "At the Bureau of Indian Standards engineering model exhibition, St. Albert's College." },
      { title: 'KTU Startup Cell Idea Pitching', date: '2025', detail: 'Second year students recognised.' },
    ],
    projects: [
      { title: 'Hand Rehabilitation Game', detail: 'Second prize of ₹5,000 at Yeldo Mar Baselios College.' },
      { title: 'Smart Fall Detection Jacket', detail: 'For the elderly. Recognised at a 2024 symposium on longevity and health.' },
      { title: 'Lower Limb Rehabilitation Game', detail: "First prize in its stream at ASPREN'25." },
    ],
  },
  ME: {
    achievements: [
      { title: 'Second prize, UAV Design and Analysis Challenge', date: 'October 2026', image: at('me/uav-2026'), detail: 'At Amal Jyothi College of Engineering.' },
      { title: 'ASME Outstanding Community Engagement Award', date: '2025-26', image: '/assets/events/asme-2026.jpg', detail: 'Won by our ASME student section.', covers: /ASME Student Section/ },
      { title: 'All India Rank 3, Quad Torc', date: '2025', image: at('me/quad-torc-2025'), detail: 'All-terrain vehicle championship, Bhopal.' },
      { title: 'All India Rank 5, Formula Kart Design Challenge', date: 'October 2024', image: at('me/formula-kart-2024'), detail: 'Team Stallions, also first in India in the cost round.' },
      { title: 'All India Rank 4, Quad Torc', date: '2024', image: at('me/quad-torc-2024'), detail: 'The only team from Kerala.' },
      { title: 'Design patent: ceiling mounted air diffuser', date: 'July 2026', image: '/assets/events/card/patent-2026.jpg', covers: /Air Diffuser/ },
    ],
    projects: [
      { title: 'Team Stallions race bike', image: at('me/race-bike'), detail: 'Built by students for the Moto Student competition.' },
      { title: 'Cryogenic treatment of cutting tools', date: '2024-25', image: at('me/cryogenic-tool'), detail: 'Funded by KTU as a student project.' },
      { title: '3D printing filament from waste plastic', detail: 'Student project funded by KTU in 2023.' },
      { title: 'Needle-less drug injector', detail: 'KTU research funding of ₹1,31,000.' },
    ],
  },
  'R&A': {
    achievements: [
      { title: 'First place, NAVIG8', date: 'October 2026', image: at('ra/navig8-2026'), detail: 'Team Source won this virtual robotics event on IEEE RAS Day.', covers: /NAVIG8/ },
      { ...ilead, covers: /ILEAD/ },
      { title: 'Second prize, line follower', date: 'February 2026', image: at('ra/laksh-2026'), detail: "At Laksh '26, Nirmala College." },
      { title: 'Third prize, RoboSoccer', date: 'January 2026', image: at('ra/robo-soccer-jyothi-2026'), detail: 'At Jyothi Engineering College.' },
      { title: 'First place, Robo Soccer', date: '2025', image: at('ra/robo-soccer-kmea-2025'), detail: "At Kapricious '25, KMEA Engineering College." },
      { title: 'Third place, 25 kg RoboWar', date: '2024', image: at('ra/robowar-cusat-2024'), detail: 'Hosted by IEEE RAS, CUSAT.' },
      { title: 'KTU Startup Cell grant', date: '2024', detail: '₹2,00,000 to two students to build their prototype.' },
      { title: 'Third prize, line tracer', date: 'March 2026', detail: 'At KMEA Engineering College.' },
    ],
    projects: [
      { title: 'AgribotNET', image: at('ra/agribotnet'), detail: 'Farm robots that pick ripe chillies and treat sick plants. First prize of ₹50,000 at an AI and robotics expo.' },
      { title: "Prabodha '26 project expo", date: 'March 2026', image: at('ra/prabodha-2026'), detail: 'Final year robotics projects with their guides.' },
    ],
  },
  MBA: {
    achievements: [
      { title: 'First place, Best Management Team', date: 'February 2026', covers: /Best Management Team/ },
      { title: 'First prize, short film', date: 'February 2024', detail: 'At Brahma 2024.' },
      { title: 'First prize, light music', date: 'February 2024', detail: 'At Brahma 2024.' },
    ],
  },
  MCA: {
    achievements: [
      { title: 'KTU Netball Champions', date: '2026', image: at('mca/netball-2026'), detail: 'Three MCA students played in our winning team.' },
      { title: 'Runner-up, BOO! 26 hackathon', date: 'October 2026', image: at('mca/boo-2026'), detail: 'Two first year students, at µLearn ASIET.' },
      { title: 'First prize, AI Prompting', date: 'October 2026', image: at('mca/prayaan-2026'), detail: 'At Prayaan, the MCA tech fest of SNGCE.' },
      { title: 'B. S. Krishnan Endowment Award', date: 'June 2026', image: at('mca/endowment-2026'), detail: 'For the toppers of the 2024-26 batch.' },
    ],
  },
};

/** Everything a department has won or built, with the older lists merged in once. */
export function workOf(key) {
  const work = departmentWork[key] || {};
  const older = departmentDetails[key] || {};
  const achievements = work.achievements || [];
  const projects = work.projects || [];
  return {
    achievements: [
      ...achievements,
      ...(older.achievements || []).filter((a) => !achievements.some((w) => w.covers?.test(a))).map((title) => ({ title })),
    ],
    projects: [
      ...projects,
      ...(older.studentProjects || []).filter((p) => !projects.some((w) => w.title === p.name)).map((p) => ({ title: p.name, detail: p.detail })),
    ],
  };
}
