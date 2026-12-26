import React, { useId } from 'react';
import './GlassIcon.css';

// Glassy 3D icons for the Quick Access cards. Each is a teal slab with a frosted
// face, and a white symbol floating a little above it. `play` runs the symbol's
// own movement. The tilt follows --gi-rx / --gi-ry, which the card sets from the
// finger or mouse position.

const INK = '#0F766E';

const GLYPHS = {
  'graduation-cap': (paint) => (
    <g className="gi-cap">
      <path d="M12.5 22v10c0 3.4 5.2 6.2 11.5 6.2s11.5-2.8 11.5-6.2V22L24 27.6Z" fill={paint} opacity="0.88" />
      <path d="M24 9 45 18.2 24 27.4 3 18.2Z" fill={paint} stroke={paint} strokeWidth="1.5" strokeLinejoin="round" />
      <g className="gi-tassel">
        <path d="M24 18.2 40 20.5V31" fill="none" stroke={INK} strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" />
        <path d="M37.6 30.5h4.8l1 6.5h-6.8Z" fill={paint} stroke={INK} strokeWidth="1.2" strokeLinejoin="round" />
      </g>
    </g>
  ),
  'map-pin': (paint) => (
    <>
      <ellipse className="gi-ripple" cx="24" cy="41" rx="10" ry="3.4" fill="none" stroke="#FFFFFF" strokeWidth="1.8" />
      <g className="gi-pin">
        <path d="M24 5c-7.9 0-14 5.9-14 13.6C10 28.4 24 40 24 40s14-11.6 14-21.4C38 10.9 31.9 5 24 5Z" fill={paint} />
        <circle cx="24" cy="18.5" r="5.6" fill={INK} />
      </g>
    </>
  ),
  'building-2': (paint) => (
    <>
      <rect x="29" y="19" width="11" height="22" rx="2" fill={paint} opacity="0.82" />
      <rect x="10" y="7" width="21" height="34" rx="2.5" fill={paint} />
      {[[14.5, 12], [22, 12], [14.5, 19.5], [22, 19.5], [14.5, 27], [22, 27], [33, 24], [33, 31.5]].map(([x, y], i) => (
        <rect key={i} className="gi-window" style={{ animationDelay: `${i * 0.11}s` }} x={x} y={y} width="4.5" height="4.5" rx="1" fill={INK} />
      ))}
      <rect x="18" y="34" width="5" height="7" rx="1" fill={INK} />
      <rect x="6" y="40" width="37" height="2.6" rx="1.3" fill="#FFFFFF" />
    </>
  ),
  calendar: (paint) => (
    <>
      <rect x="7" y="10" width="34" height="31" rx="6" fill={paint} />
      <path d="M7 19v-3a6 6 0 0 1 6-6h22a6 6 0 0 1 6 6v3Z" fill={INK} />
      {[[13, 24], [21.5, 24], [30, 24], [13, 32], [21.5, 32]].map(([x, y]) => (
        <rect key={`${x}-${y}`} x={x} y={y} width="5" height="5" rx="1.3" fill={INK} opacity="0.42" />
      ))}
      <rect className="gi-date" x="29.500" y="31.5" width="6" height="6" rx="1.8" fill="#14B8A6" />
      <rect className="gi-page" x="7" y="19" width="34" height="22" rx="4" fill="#FFFFFF" opacity="0" />
      <path d="M15.500 6v8M32.500 6v8" stroke="#FFFFFF" strokeWidth="3.6" strokeLinecap="round" />
    </>
  ),
  'clipboard-list': (paint) => (
    <>
      <rect x="9" y="9" width="30" height="34" rx="5" fill={paint} />
      <rect x="16.500" y="5" width="15" height="9" rx="3.2" fill={INK} />
      {[21, 28.5, 36].map((y, i) => (
        <g key={y}>
          <path className="gi-tick" style={{ animationDelay: `${i * 0.24}s` }} d={`M14.5 ${y}l2.6 2.5 4.4-5`} fill="none" stroke={INK} strokeWidth="2.6" strokeLinecap="round" strokeLinejoin="round" pathLength="1" />
          <path d={`M25.5 ${y}h8.500`} stroke={INK} strokeWidth="2.6" strokeLinecap="round" opacity="0.5" />
        </g>
      ))}
    </>
  ),
  briefcase: (paint) => (
    <g className="gi-case">
      <path className="gi-handle" d="M17 16v-4.500a3.500 3.500 0 0 1 3.500-3.500h7a3.500 3.500 0 0 1 3.500 3.500V16" fill="none" stroke="#FFFFFF" strokeWidth="3.6" strokeLinecap="round" />
      <rect x="5" y="15" width="38" height="26" rx="6" fill={paint} />
      <path d="M5 25.500c6 3.500 12.500 5 19 5s13-1.5 19-5" fill="none" stroke={INK} strokeWidth="2.2" opacity="0.75" />
      <rect className="gi-latch" x="20" y="26.500" width="8" height="8" rx="2.4" fill={INK} />
    </g>
  ),
};

export function GlassIcon({ name, size = 68, play = false }) {
  const uid = useId().replace(/:/g, '');
  const glyph = GLYPHS[name];
  return (
    <span className="gi" data-play={play ? 'true' : undefined} data-icon={name} aria-hidden="true" style={{ width: size, height: size }}>
      <span className="gi-shadow" />
      <span className="gi-body">
        <span className="gi-side" />
        <span className="gi-face"><span className="gi-glint" /></span>
        <svg className="gi-glyph" viewBox="0 0 48 48" width={size * 0.7} height={size * 0.7}>
          <defs>
            <linearGradient id={`gi_${uid}`} x1="0" y1="0" x2="0" y2="1">
              <stop offset="0" stopColor="#FFFFFF" />
              <stop offset="1" stopColor="#D5FBF3" />
            </linearGradient>
          </defs>
          {glyph && glyph(`url(#gi_${uid})`)}
        </svg>
      </span>
    </span>
  );
}
