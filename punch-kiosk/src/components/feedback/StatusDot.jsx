import React from 'react';

/**
 * StatusDot — a small dot with the dotPulse animation, optionally followed
 * by a label. Turquoise + pulsing by default (the "online / ready"
 * indicator); pass `active={false}` for a dimmed, still dot -- e.g. the
 * Header's camera indicator when Kiosk/greetingd reports no face in frame
 * (still connected/working, just nothing to pulse about right now).
 */
export function StatusDot({ label, size = 8, labelColor = '#737373', active = true, style = {} }) {
  return (
    <span style={{ display: 'inline-flex', alignItems: 'center', gap: 8, ...style }}>
      <span
        style={{
          width: size,
          height: size,
          borderRadius: '50%',
          background: active ? '#14B8A6' : '#D4D4D4',
          animation: active ? 'dotPulse 2.2s ease-in-out infinite' : 'none',
          flex: 'none',
        }}
      />
      {label && (
        <span style={{ fontFamily: "'JetBrains Mono', ui-monospace, monospace", fontSize: 12, color: labelColor }}>
          {label}
        </span>
      )}
    </span>
  );
}
