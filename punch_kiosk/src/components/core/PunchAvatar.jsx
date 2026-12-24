import React from 'react';
import { PunchHeadSvg } from './PunchArtwork.jsx';

/**
 * PunchAvatar — lightweight pure-SVG headshot using the robot head from the HTML rig.
 * Zero video memory; switches between 'Round', 'Happy', 'Wink', and 'Think'.
 */
export function PunchAvatar({
  size = 36,
  expression = 'Happy',
  background = 'var(--punch-gradient-avatar)',
  alt = 'Punch AI avatar',
  style = {},
}) {
  const pad = Math.max(2, Math.round(size * 0.08));

  return (
    <span
      role="img"
      aria-label={alt}
      style={{
        flex: 'none',
        width: size,
        height: size,
        borderRadius: '50%',
        background,
        overflow: 'hidden',
        display: 'inline-flex',
        alignItems: 'center',
        justifyContent: 'center',
        position: 'relative',
        padding: pad,
        ...style,
      }}
    >
      <div
        style={{
          width: '100%',
          height: '100%',
          animation: 'punchFloat 4.2s ease-in-out infinite',
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'center',
        }}
      >
        <PunchHeadSvg expression={expression} />
      </div>
    </span>
  );
}
