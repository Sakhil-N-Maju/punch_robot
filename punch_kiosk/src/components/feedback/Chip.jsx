import React from 'react';
import { Icon } from '../core/Icon.jsx';

/**
 * Chip — rounded-full topic / quick-question pill that leads with an animated
 * Lucide icon. variant: pill (compact, greeting) | box (larger, chat empty grid).
 */
export function Chip({ label, icon, iconAnim = 'iconFloat', variant = 'pill', onClick, style = {} }) {
  const [hover, setHover] = React.useState(false);
  const [press, setPress] = React.useState(false);
  const isBox = variant === 'box';
  const lift = hover || press;

  return (
    <button
      onClick={onClick}
      onMouseEnter={() => setHover(true)}
      onMouseLeave={() => { setHover(false); setPress(false); }}
      onPointerDown={() => setPress(true)}
      onPointerUp={() => setPress(false)}
      onPointerCancel={() => setPress(false)}
      style={{
        display: 'inline-flex',
        alignItems: 'center',
        gap: isBox ? 12 : 10,
        padding: isBox ? '20px' : '12px 22px',
        minHeight: 44, /* WCAG touch target */
        width: isBox ? '100%' : 'auto',
        justifyContent: isBox ? 'flex-start' : 'center',
        background: lift ? 'var(--punch-turquoise-soft)' : 'var(--punch-surface)',
        border: `1px solid ${lift ? 'var(--punch-turquoise-ring)' : 'var(--punch-border)'}`,
        borderRadius: isBox ? 'var(--punch-radius-button)' : 'var(--punch-radius-pill)',
        cursor: 'pointer',
        boxShadow: 'var(--punch-shadow-card)',
        transform: press ? 'scale(0.96)' : 'scale(1)',
        transition: 'all 0.2s var(--punch-ease)',
        fontFamily: 'var(--punch-font-body)',
        fontSize: isBox ? 16 : 15,
        fontWeight: 500,
        color: lift ? 'var(--punch-turquoise-text)' : (isBox ? 'var(--punch-text)' : 'var(--punch-text-secondary)'),
        textAlign: 'left',
        ...style,
      }}
    >
      <Icon name={icon} size={isBox ? 18 : 16} color={lift ? 'var(--punch-turquoise-text)' : 'var(--punch-turquoise)'} anim={iconAnim} />
      {label}
    </button>
  );
}
