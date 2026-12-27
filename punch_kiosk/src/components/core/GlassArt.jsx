import React, { useId } from 'react';

// The artwork behind <Icon>, on a 48 x 48 board. Each icon has two layers:
// a solid teal shape at the back, and a frosted shape in front of it. The part
// of the back shape that lies behind the front one is drawn again, blurred, which
// is what makes the front look like frosted glass.

// The everyday look: two rounded tiles with the Lucide symbol on the front one.
const TILE = {
  back: <rect x="5" y="5" width="30" height="31" rx="10" transform="rotate(-11 20 20)" />,
  front: <rect x="13" y="13" width="31" height="31" rx="10" />,
  symbol: { x: 28.5, y: 28.5, size: 20 },
};

// Icons that have a shape of their own, like the objects they stand for.
const line = { fill: 'none', stroke: '#FFFFFF', strokeWidth: 3, strokeLinecap: 'round', strokeLinejoin: 'round' };

const SHAPES = {
  'graduation-cap': {
    back: <path d="M17 4 33 12 17 20 1 12ZM7 16v9c0 3 4.5 5 10 5s10-2 10-5v-9l-10 5Z" transform="translate(2 2) rotate(-8 17 17)" />,
    front: <path d="M28 14 47 23 28 32 9 23ZM16 29v9c0 3.5 5.4 6 12 6s12-2.5 12-6v-9l-12 6Z" />,
    detail: <path {...line} d="M28 23 41 26v9" />,
  },
  'map-pin': {
    back: <path d="M17 2c-8 0-14 6-14 14 0 10 14 22 14 22s14-12 14-22c0-8-6-14-14-14Z" transform="rotate(-12 17 20)" />,
    front: <path d="M29 10c-8.5 0-15 6.4-15 14.600C14 35 29 46 29 46s15-11 15-21.4C44 16.4 37.5 10 29 10Z" />,
    detail: <circle {...line} cx="29" cy="24.5" r="5" />,
  },
  'building-2': {
    back: <rect x="4" y="4" width="23" height="32" rx="6" transform="rotate(-8 15 20)" />,
    front: <path d="M19 12h14a5 5 0 0 1 5 5v5h3a4 4 0 0 1 4 4v14a4 4 0 0 1-4 4H19a5 5 0 0 1-5-5V17a5 5 0 0 1 5-5Z" />,
    detail: <path {...line} d="M21 21h3M29 21h1M21 28h3M29 28h1M21 35h3M29 35h1M39 30v1M39 36v1" />,
  },
  calendar: {
    back: <rect x="4" y="6" width="30" height="30" rx="9" transform="rotate(-11 19 21)" />,
    front: <rect x="13" y="14" width="31" height="30" rx="9" />,
    detail: (
      <>
        <path {...line} d="M21 10v8M36 10v8M19 26h19" />
        <path {...line} strokeWidth="4" d="M21 34h.1M28.5 34h.1M36 34h.1" />
      </>
    ),
  },
  'clipboard-list': {
    back: <rect x="5" y="5" width="27" height="33" rx="8" transform="rotate(-11 18 21)" />,
    front: <path d="M20 11h17a7 7 0 0 1 7 7v21a7 7 0 0 1-7 7H20a7 7 0 0 1-7-7V18a7 7 0 0 1 7-7Z" />,
    detail: <path {...line} d="M24 11h9M20 24l2 2 3.5-4M30 24h7M20 34l2 2 3.5-4M30 34h7" />,
  },
  briefcase: {
    back: <rect x="3" y="9" width="30" height="25" rx="8" transform="rotate(-10 18 21)" />,
    front: <rect x="11" y="18" width="34" height="26" rx="8" />,
    detail: <path {...line} d="M21 18v-3a4 4 0 0 1 4-4h6a4 4 0 0 1 4 4v3M19 28h6M24 31h8" />,
  },
  'message-square-warning': {
    back: <rect x="3" y="5" width="30" height="27" rx="9" transform="rotate(-10 18 18)" />,
    front: <path d="M21 13h16a8 8 0 0 1 8 8v11a8 8 0 0 1-8 8H24l-9 6v-8a8 8 0 0 1-2-5V21a8 8 0 0 1 8-8Z" />,
    detail: <path {...line} strokeWidth="3.5" d="M29 20v8M29 34h.1" />,
  },
  mail: {
    back: <rect x="4" y="6" width="31" height="28" rx="8" transform="rotate(-11 19 20)" />,
    front: <rect x="11" y="15" width="34" height="28" rx="8" />,
    detail: <path {...line} d="M19 24l9 7 9-7" />,
  },
};

export function GlassArt({ name, Glyph, box, onDark }) {
  const uid = useId().replace(/:/g, '');
  const small = box < 30;
  const { back, front, detail, symbol } = SHAPES[name] || TILE;
  const at = symbol || TILE.symbol;
  const size = small ? at.size + 5 : at.size;

  // On a teal button or a dark overlay: one pane of white glass and a white symbol.
  if (onDark) {
    return (
      <svg viewBox="0 0 48 48" width="100%" height="100%">
        <rect x="5" y="5" width="38" height="38" rx="13" fill="#FFFFFF" opacity="0.2" transform="rotate(-9 24 24)" />
        <Glyph x={9} y={9} size={30} color="#FFFFFF" strokeWidth={2.4} />
      </svg>
    );
  }

  return (
    <svg viewBox="0 0 48 48" width="100%" height="100%" style={{ overflow: 'visible' }}>
      <defs>
        <linearGradient id={`b_${uid}`} x1="0" y1="0" x2="1" y2="1">
          <stop offset="0" stopColor="#14B8A6" />
          <stop offset="1" stopColor="#0F766E" />
        </linearGradient>
        <linearGradient id={`f_${uid}`} x1="0" y1="0" x2="1" y2="1">
          <stop offset="0" stopColor="#99F6E4" stopOpacity="0.55" />
          <stop offset="1" stopColor="#14B8A6" stopOpacity="0.78" />
        </linearGradient>
        <linearGradient id={`e_${uid}`} x1="0" y1="0" x2="1" y2="1">
          <stop offset="0" stopColor="#FFFFFF" stopOpacity="0.95" />
          <stop offset="0.5" stopColor="#FFFFFF" stopOpacity="0.15" />
          <stop offset="1" stopColor="#FFFFFF" stopOpacity="0.55" />
        </linearGradient>
        <clipPath id={`c_${uid}`}>{front}</clipPath>
        <filter id={`s_${uid}`} x="-60%" y="-60%" width="220%" height="220%">
          <feGaussianBlur stdDeviation="2.6" />
        </filter>
      </defs>

      <g fill={`url(#b_${uid})`}>{back}</g>

      {/* the frosted layer: a soft base, the blurred back shape, then the tint */}
      <g clipPath={`url(#c_${uid})`}>
        <rect width="48" height="48" fill="#E6FBF7" opacity="0.9" />
        <g filter={`url(#s_${uid})`} fill={`url(#b_${uid})`}>{back}</g>
        <rect width="48" height="48" fill={`url(#f_${uid})`} />
      </g>
      <g fill="none" stroke={`url(#e_${uid})`} strokeWidth="1.2">{front}</g>

      <g className="pi-mark">
        {detail || <Glyph x={at.x - size / 2} y={at.y - size / 2} size={size} color="#FFFFFF" strokeWidth={small ? 3 : 2.5} />}
      </g>
    </svg>
  );
}
