import React from 'react';
import { Icon } from './Icon.jsx';

/**
 * Button — primary action control. Variants: primary (turquoise gradient),
 * secondary (white + grey border), ghost.
 */
export function Button({
  children,
  variant = 'primary',
  size = 'md',
  icon,
  iconRight,
  disabled = false,
  onClick,
  style = {},
  ...rest
}) {
  const [hover, setHover] = React.useState(false);
  const [press, setPress] = React.useState(false);

  const sizes = {
    sm: { padding: '0 16px', height: 40, font: 14 },
    md: { padding: '0 24px', height: 52, font: 16 },
    lg: { padding: '0 32px', height: 60, font: 17 },
  }[size];

  const variants = {
    primary: {
      // Deep gradient so white label text holds >=4.5:1 across the surface.
      background: 'var(--punch-gradient-user-bubble)',
      color: '#FFFFFF',
      border: '1.5px solid transparent',
      boxShadow: hover ? '0 8px 28px rgba(20,184,166,0.30)' : '0 4px 16px rgba(20,184,166,0.20)',
    },
    secondary: {
      background: hover ? 'var(--punch-turquoise-soft)' : 'var(--punch-surface)',
      color: hover ? 'var(--punch-turquoise-text)' : 'var(--punch-text)',
      border: `1.5px solid ${hover ? 'var(--punch-turquoise-ring)' : 'var(--punch-border)'}`,
      boxShadow: '0 2px 8px rgba(0,0,0,0.05)',
    },
    ghost: {
      background: hover ? 'var(--punch-turquoise-soft)' : 'transparent',
      color: hover ? 'var(--punch-turquoise-text)' : 'var(--punch-text-secondary)',
      border: '1.5px solid transparent',
      boxShadow: 'none',
    },
  }[variant];

  return (
    <button
      onClick={disabled ? undefined : onClick}
      onMouseEnter={() => setHover(true)}
      onMouseLeave={() => { setHover(false); setPress(false); }}
      onPointerDown={() => setPress(true)}
      onPointerUp={() => setPress(false)}
      onPointerCancel={() => setPress(false)}
      disabled={disabled}
      style={{
        display: 'inline-flex',
        alignItems: 'center',
        justifyContent: 'center',
        gap: 10,
        height: sizes.height,
        padding: sizes.padding,
        fontFamily: 'var(--punch-font-body)',
        fontSize: sizes.font,
        fontWeight: 600,
        borderRadius: 'var(--punch-radius-button)',
        cursor: disabled ? 'not-allowed' : 'pointer',
        opacity: disabled ? 0.45 : 1,
        transform: press ? 'scale(0.98)' : 'scale(1)',
        transition: 'all 0.18s var(--punch-ease)',
        whiteSpace: 'nowrap',
        ...variants,
        ...style,
      }}
      {...rest}
    >
      {icon && <Icon name={icon} size={sizes.font + 2} color={variant === 'primary' ? '#FFFFFF' : 'currentColor'} strokeWidth={2} />}
      {children}
      {iconRight && <Icon name={iconRight} size={sizes.font + 2} color={variant === 'primary' ? '#FFFFFF' : 'currentColor'} strokeWidth={2} />}
    </button>
  );
}
