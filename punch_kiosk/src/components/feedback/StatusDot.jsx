import React from 'react';

/**
 * StatusDot — a small dot with the dotPulse animation, optionally followed
 * by a label. Turquoise + pulsing by default (the "online / ready"
 * indicator); pass `active={false}` for a dimmed, still dot -- e.g. the
 * Header's camera indicator when Kiosk/greetingd reports no face in frame
 * (still connected/working, just nothing to pulse about right now).
 */
export function StatusDot({ label, size = 8, labelColor = 'var(--punch-text-muted)', active = true, style = {} }) {
  return (
    <span style={{ display: 'inline-flex', alignItems: 'center', gap: 8, ...style }}>
      <span
        style={{
          position: 'relative',
          display: 'inline-flex',
          width: size,
          height: size,
          flex: 'none',
        }}
      >
        {active && (
          <span
            style={{
              position: 'absolute',
              inset: 0,
              borderRadius: '50%',
              background: 'rgba(20,184,166,0.5)',
              animation: 'dotPulse 2.2s ease-out infinite',
              pointerEvents: 'none',
            }}
          />
        )}
        <span
          style={{
            position: 'relative',
            width: size,
            height: size,
            borderRadius: '50%',
            background: active ? 'var(--punch-online)' : 'var(--punch-dot-inactive)',
          }}
        />
      </span>
      {label && (
        <span style={{ fontFamily: 'var(--punch-font-mono)', fontSize: 12, color: labelColor }}>
          {label}
        </span>
      )}
    </span>
  );
}
