import React from 'react';
import { Icon } from '../core/Icon.jsx';
import { Tag } from '../feedback/Tag.jsx';

/**
 * QuickAccessCard — the white tile in the Home "Quick Access" grid. Turquoise
 * icon container top-left, grey TAG top-right, Sora title, body, and a chevron
 * that nudges right on hover.
 *
 * `featured` (the Ask Punch tile) carries its turquoise-gradient border and
 * soft fill AT REST — hover never fires on a touchscreen, so the primary
 * action has to be distinguishable without it.
 *
 * Press feedback uses pointer events: mouse events are synthesized late (or
 * not at all) under touch, so onMouseDown alone gives no tactile response.
 */
export function QuickAccessCard({ title, body, icon, iconAnim, tag, featured = false, onClick, style = {} }) {
  const [hover, setHover] = React.useState(false);
  const [press, setPress] = React.useState(false);

  const lift = hover || press;
  const gradientBorder = featured; // always on for the featured tile

  return (
    <button
      onClick={onClick}
      onMouseEnter={() => setHover(true)}
      onMouseLeave={() => { setHover(false); setPress(false); }}
      onPointerDown={() => setPress(true)}
      onPointerUp={() => setPress(false)}
      onPointerCancel={() => setPress(false)}
      style={{
        position: 'relative',
        display: 'flex',
        flexDirection: 'column',
        textAlign: 'left',
        padding: '28px 24px',
        backgroundColor: lift || featured ? 'var(--punch-turquoise-soft)' : 'var(--punch-surface)',
        borderRadius: 'var(--punch-radius-card)',
        border: gradientBorder ? '1px solid transparent' : `1px solid ${lift ? 'var(--punch-turquoise-ring)' : 'var(--punch-border)'}`,
        backgroundImage: gradientBorder
          ? `linear-gradient(${lift ? '#F0FDFA,#F0FDFA' : '#F0FDFA,#FFFFFF'}), var(--punch-gradient-turquoise)`
          : 'none',
        backgroundOrigin: gradientBorder ? 'border-box' : 'padding-box',
        backgroundClip: gradientBorder ? 'padding-box, border-box' : 'border-box',
        boxShadow: lift
          ? 'var(--punch-shadow-card-hover)'
          : featured
            ? '0 4px 16px rgba(20,184,166,0.10)'
            : 'var(--punch-shadow-card)',
        cursor: 'pointer',
        transform: press ? 'scale(0.97)' : hover ? 'scale(1.02)' : 'scale(1)',
        transition: 'all 0.22s var(--punch-ease)',
        ...style,
      }}
    >
      <div style={{ display: 'flex', alignItems: 'flex-start', justifyContent: 'space-between', marginBottom: 20 }}>
        <span style={{ display: 'inline-flex', alignItems: 'center', justifyContent: 'center', width: 52, height: 52, borderRadius: 'var(--punch-radius-icon)', background: featured ? 'var(--punch-surface)' : 'var(--punch-turquoise-soft)' }}>
          <Icon name={icon} size={26} color="var(--punch-turquoise)" strokeWidth={2} anim={lift ? iconAnim : undefined} />
        </span>
        {tag && <Tag variant={featured ? 'turquoise' : 'neutral'}>{tag}</Tag>}
      </div>

      <div style={{ fontFamily: 'var(--punch-font-display)', fontSize: 20, fontWeight: 600, color: 'var(--punch-text)', marginBottom: 8 }}>
        {title}
      </div>
      <div style={{ fontFamily: 'var(--punch-font-body)', fontSize: 15, fontWeight: 400, color: 'var(--punch-text-secondary)', lineHeight: 1.6 }}>
        {body}
      </div>

      <span style={{ marginTop: 'auto', alignSelf: 'flex-end', paddingTop: 16, display: 'inline-flex', transform: lift ? 'translateX(4px)' : 'translateX(0)', transition: 'transform 0.22s var(--punch-ease)' }}>
        <Icon name="chevron-right" size={20} color={featured ? 'var(--punch-turquoise-text)' : 'var(--punch-text-muted)'} />
      </span>
    </button>
  );
}
