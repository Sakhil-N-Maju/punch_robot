// Photos shown in place of icons. Paths are served from public/.
// The hd/ and departments/ files are fetched by get_college_photos.bat.
const hd = (name) => `/assets/hd/${name}.jpg`;

export const PANEL_PHOTOS = {
  academics: hd('academics'),
  campus: hd('campus'),
  about: hd('about'),
  events: hd('events'),
  admissions: hd('admissions'),
  placement: '/assets/campus/iedc/07.jpg',
};

// Older photos already in the repo, shown while a downloaded one is missing.
const FALLBACKS = {
  [hd('academics')]: '/assets/campus/central/01.png',
  [hd('campus')]: '/assets/campus/fests/03.png',
  [hd('about')]: '/assets/about/campus.jpg',
  [hd('events')]: '/assets/campus/iedc/03.jpg',
  [hd('admissions')]: '/assets/campus/hostel/01.jpg',
  [hd('library')]: '/assets/campus/library/01.jpg',
};

/** <img onError> helper: switches to the older photo. False if there is none. */
export function swapToFallback(event) {
  const next = FALLBACKS[event.currentTarget.getAttribute('src')];
  if (next) event.currentTarget.src = next;
  return Boolean(next);
}

// Department photos from the college website. Without the file, the icon shows.
const dept = (name) => `/assets/departments/${name}.jpg`;
export const PROGRAM_PHOTOS = {
  ug: {
    CE: dept('ce'), CSE: dept('cse'), AI: dept('ai'), DS: dept('ds'), ECE: dept('ece'),
    EEE: dept('eee'), EBE: dept('ebe'), ME: dept('me'), 'R&A': dept('ra'),
  },
  pg: {
    'Computer Science & Engineering': dept('mtech-cse'),
    'Power Electronics & Power Systems': dept('mtech-power'),
    'VLSI & Embedded Systems': dept('mtech-vlsi'),
  },
  business: { MBA: dept('mba'), MCA: dept('mca') },
};
