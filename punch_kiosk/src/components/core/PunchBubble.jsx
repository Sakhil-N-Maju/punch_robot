import React, { useId } from 'react';

// Comic speech bubbles: black outline, solid offset shadow and a halftone
// dot shadow behind it. Each shape is drawn in a 310 x 200 box and may be made
// of several pieces; they are outlined as one. `text` is the area inside the
// shape where words fit, in the same units.
const DRAW_W = 310;
const DRAW_H = 200;

// Size on the screen. Smaller than the drawing box, and squashed a little more
// in height so the bubble stays below the top bar and above Punch's head.
export const BUBBLE_W = 244;
export const BUBBLE_H = 142;

// A shape's text area as percentages, so it follows whatever size is shown.
export const textArea = ({ left, top, width, height }) => ({
  left: `${(left / DRAW_W) * 100}%`,
  top: `${(top / DRAW_H) * 100}%`,
  width: `${(width / DRAW_W) * 100}%`,
  height: `${(height / DRAW_H) * 100}%`,
});

const circles = (list) => list.map(([cx, cy, r]) => <circle key={`${cx},${cy}`} cx={cx} cy={cy} r={r} />);

export const BUBBLES = {
  oval: {
    text: { left: 40, top: 36, width: 214, height: 96 },
    shape: (
      <>
        <ellipse cx="146" cy="82" rx="136" ry="72" />
        <path d="M184 140 C198 162 218 178 248 184 C232 170 228 154 232 134 Z" />
      </>
    ),
  },
  round: {
    text: { left: 46, top: 40, width: 204, height: 98 },
    shape: (
      <>
        <ellipse cx="148" cy="87" rx="120" ry="81" />
        <path d="M196 150 C208 170 224 180 246 184 C238 170 240 156 248 136 Z" />
      </>
    ),
  },
  box: {
    text: { left: 28, top: 30, width: 238, height: 106 },
    shape: (
      <>
        <rect x="12" y="18" width="270" height="130" rx="18" />
        <path d="M188 146 Q202 172 240 184 Q228 168 232 146 Z" />
      </>
    ),
  },
  thought: {
    text: { left: 48, top: 34, width: 200, height: 94 },
    shape: (
      <>
        <ellipse cx="146" cy="80" rx="112" ry="56" />
        {circles([[60, 62, 34], [106, 40, 36], [166, 34, 34], [222, 52, 36], [248, 92, 32],
          [208, 116, 34], [150, 122, 34], [92, 120, 34], [48, 100, 34]])}
        {circles([[222, 168, 13], [238, 187, 7]])}
      </>
    ),
  },
  scallop: {
    text: { left: 46, top: 40, width: 204, height: 92 },
    shape: (
      <>
        <ellipse cx="146" cy="88" rx="118" ry="56" />
        {circles([[70, 66, 40], [134, 48, 44], [206, 56, 40], [248, 94, 32], [206, 120, 36],
          [132, 126, 34], [62, 112, 36]])}
        <path d="M200 144 C212 164 226 176 250 184 C224 186 200 176 176 154 Z" />
      </>
    ),
  },
  burst: {
    text: { left: 60, top: 44, width: 172, height: 82 },
    shape: (
      <path d="M8 74 L52 62 L30 26 L84 34 L98 6 L134 28 L174 4 L190 32 L250 16 L240 52 L292 60 L252 86
        L286 122 L234 122 L250 186 L196 138 L170 166 L142 138 L100 164 L88 134 L34 146 L54 110 Z" />
    ),
  },
};

export function PunchBubble({ kind }) {
  const uid = useId().replace(/:/g, '');
  const bubble = BUBBLES[kind] || BUBBLES.oval;
  const ink = '#221F20';
  return (
    <svg
      viewBox={`0 0 ${DRAW_W} ${DRAW_H}`}
      preserveAspectRatio="none"
      width="100%"
      height="100%"
      style={{ display: 'block', overflow: 'visible' }}
      aria-hidden="true"
    >
      <defs>
        <g id={`shape_${uid}`} strokeLinejoin="round">{bubble.shape}</g>
        <pattern id={`dots_${uid}`} width="8.5" height="8.5" patternUnits="userSpaceOnUse" patternTransform="rotate(45)">
          <circle cx="3" cy="3" r="2.4" fill={ink} />
        </pattern>
      </defs>
      <use href={`#shape_${uid}`} x="20" y="17" fill={`url(#dots_${uid})`} />
      <use href={`#shape_${uid}`} x="6" y="5" fill={ink} stroke={ink} strokeWidth="8" />
      {/* a thick outline first, then the white fill on top, so the pieces read as one shape */}
      <use href={`#shape_${uid}`} fill={ink} stroke={ink} strokeWidth="8" />
      <use href={`#shape_${uid}`} fill="#FFFFFF" data-bubble-fill="" />
    </svg>
  );
}
