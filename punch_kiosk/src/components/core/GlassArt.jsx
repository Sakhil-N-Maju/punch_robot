import React, { useId } from 'react';

// The artwork behind <Icon>, drawn on a 48-unit board: one light frosted-glass
// shape with a white symbol on it. `view` is the part of the board each icon
// shows, so that its shape sits centred and fills the icon's box.

// The everyday look: a rounded tile with the Lucide symbol on it.
const TILE = {
  front: <rect x="13" y="13" width="31" height="31" rx="10" />,
  symbol: { x: 28.5, y: 28.5, size: 20 },
  view: '10 10 37 37',
};

// Icons that have a shape of their own, like the objects they stand for.
const line = { fill: 'none', stroke: '#FFFFFF', strokeWidth: 3, strokeLinecap: 'round', strokeLinejoin: 'round' };

const rim = { ...line, stroke: '#2FBFAE' };

const SHAPES = {
  'graduation-cap': {
    view: '8 9 40 40',
    front: <path d="M28 14 47 23 28 32 9 23ZM16 29v9c0 3.5 5.4 6 12 6s12-2.5 12-6v-9l-12 6Z" />,
    detail: (
      <>
        <path {...rim} d="M42 26v10" />
        <path {...line} d="M28 23l13 3" />
      </>
    ),
  },
  'map-pin': {
    view: '10 9 38 38',
    front: <path d="M29 10c-8.5 0-15 6.4-15 14.600C14 35 29 46 29 46s15-11 15-21.4C44 16.4 37.5 10 29 10Z" />,
    detail: <circle {...line} cx="29" cy="24.5" r="5" />,
  },
  'building-2': {
    view: '10 9 39 39',
    front: <path d="M19 12h14a5 5 0 0 1 5 5v5h3a4 4 0 0 1 4 4v14a4 4 0 0 1-4 4H19a5 5 0 0 1-5-5V17a5 5 0 0 1 5-5Z" />,
    detail: <path {...line} d="M21 21h3M29 21h1M21 28h3M29 28h1M21 35h3M29 35h1M39 30v1M39 36v1" />,
  },
  calendar: {
    view: '9 8 39 39',
    front: <rect x="13" y="14" width="31" height="30" rx="9" />,
    detail: (
      <>
        <path {...rim} d="M21 10v4M36 10v4" />
        <path {...line} d="M21 15v3M36 15v3M19 26h19" />
        <path {...line} strokeWidth="4" d="M21 34h.1M28.5 34h.1M36 34h.1" />
      </>
    ),
  },
  'clipboard-list': {
    view: '9 9 39 39',
    front: <path d="M20 11h17a7 7 0 0 1 7 7v21a7 7 0 0 1-7 7H20a7 7 0 0 1-7-7V18a7 7 0 0 1 7-7Z" />,
    detail: <path {...line} d="M24 11h9M20 24l2 2 3.5-4M30 24h7M20 34l2 2 3.5-4M30 34h7" />,
  },
  briefcase: {
    view: '8 8 40 40',
    front: <rect x="11" y="18" width="34" height="26" rx="8" />,
    detail: (
      <>
        <path {...rim} d="M21 18v-3a4 4 0 0 1 4-4h6a4 4 0 0 1 4 4v3" />
        <path {...line} d="M19 29h18" />
      </>
    ),
  },
  'message-square-warning': {
    view: '9 10 40 40',
    front: <path d="M21 13h16a8 8 0 0 1 8 8v11a8 8 0 0 1-8 8H24l-9 6v-8a8 8 0 0 1-2-5V21a8 8 0 0 1 8-8Z" />,
    detail: <path {...line} strokeWidth="3.5" d="M29 20v8M29 34h.1" />,
  },
  mail: {
    view: '9 10 38 38',
    front: <rect x="11" y="15" width="34" height="28" rx="8" />,
    detail: <path {...line} d="M19 24l9 7 9-7" />,
  },
};

export function GlassArt({ name, Glyph, box, onDark }) {
  const uid = useId().replace(/:/g, '');
  const small = box < 30;
  const { front, detail, symbol, view = TILE.view } = SHAPES[name] || TILE;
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
    <svg viewBox={view} width="100%" height="100%" style={{ overflow: 'visible' }}>
      <defs>
        <linearGradient id={`f_${uid}`} x1="0" y1="0" x2="1" y2="1">
          <stop offset="0" stopColor="#5EEAD4" stopOpacity="0.75" />
          <stop offset="1" stopColor="#14B8A6" stopOpacity="0.85" />
        </linearGradient>
        <linearGradient id={`e_${uid}`} x1="0" y1="0" x2="1" y2="1">
          <stop offset="0" stopColor="#FFFFFF" stopOpacity="0.95" />
          <stop offset="0.5" stopColor="#FFFFFF" stopOpacity="0.15" />
          <stop offset="1" stopColor="#FFFFFF" stopOpacity="0.55" />
        </linearGradient>
      </defs>

      <g fill={`url(#f_${uid})`}>{front}</g>
      <g fill="none" stroke={`url(#e_${uid})`} strokeWidth="1.2">{front}</g>

      <g className="pi-mark">
        {detail || <Glyph x={at.x - size / 2} y={at.y - size / 2} size={size} color="#FFFFFF" strokeWidth={small ? 3 : 2.5} />}
      </g>
    </svg>
  );
}
