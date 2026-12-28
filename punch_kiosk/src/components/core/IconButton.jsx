import React from 'react';
import { Icon } from './Icon.jsx';

/**
 * IconButton — circular icon-only control. Used for the mic (turquoise gradient,
 * pulse ring) and the chat send button (turquoise when active, grey when idle).
 */
export function IconButton({ icon, variant = 'solid', size: asked = 72, active = true, pulse = false, onClick, ariaLabel, style = {} }) {
  const size = Math.max(asked, 72); // nothing smaller than a fingertip can hit
  const [hover, setHover] = React.useState(false);
  const [press, setPress] = React.useState(false);

  const solid = {
    // Deep gradient: the white glyph needs >=3:1 against the whole surface;
    // the old #2DD4BF light end was ~1.8:1.
    background: active ? 'var(--punch-gradient-deep)' : 'var(--punch-border)',
    color: active ? '#FFFFFF' : 'var(--punch-text-muted)',
    boxShadow: active ? 'var(--punch-shadow-mic)' : 'none',
    border: 'none',
  };
  const flat = {
    background: hover || press ? 'var(--punch-turquoise-soft)' : 'var(--punch-surface)',
    color: hover || press ? 'var(--punch-turquoise-text)' : 'var(--punch-text-secondary)',
    boxShadow: 'none',
    border: `1px solid ${hover || press ? 'var(--punch-turquoise-ring)' : 'var(--punch-border)'}`,
  };
  const v = variant === 'solid' ? solid : flat;

  return (
    <button
      onClick={onClick}
      aria-label={ariaLabel}
      onMouseEnter={() => setHover(true)}
      onMouseLeave={() => { setHover(false); setPress(false); }}
      onPointerDown={() => setPress(true)}
      onPointerUp={() => setPress(false)}
      onPointerCancel={() => setPress(false)}
      style={{
        position: 'relative',
        display: 'inline-flex',
        alignItems: 'center',
        justifyContent: 'center',
        width: size,
        height: size,
        borderRadius: '50%',
        cursor: 'pointer',
        transform: press ? 'scale(0.94)' : hover ? 'scale(1.06)' : 'scale(1)',
        transition: 'all 0.2s var(--punch-ease)',
        ...v,
        ...style,
      }}
    >
      {pulse && active && (
        <span
          style={{
            position: 'absolute',
            inset: 0,
            borderRadius: '50%',
            background: 'rgba(20,184,166,0.4)',
            animation: 'pulseRing 2.4s ease-out infinite',
            pointerEvents: 'none',
          }}
        />
      )}
      <Icon name={icon} size={Math.round(size * 0.4)} tile={Math.round(size * 0.78)} round color={variant === 'solid' && active ? '#FFFFFF' : 'currentColor'} strokeWidth={1.6} />
    </button>
  );
}
