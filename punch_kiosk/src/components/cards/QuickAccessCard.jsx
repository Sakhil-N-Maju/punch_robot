import React from 'react';
import { Icon } from '../core/Icon.jsx';
import { Tag } from '../feedback/Tag.jsx';
import { swapToFallback } from '../../data/photos.js';

/**
 * QuickAccessCard — the white tile in the Home "Quick Access" grid. A campus
 * photo across the top with the TAG on it, then Sora title, chevron (nudges
 * right on hover) and body.
 *
 * `featured` (the Ask Punch tile) carries its turquoise-gradient border and
 * soft fill AT REST — hover never fires on a touchscreen, so the primary
 * action has to be distinguishable without it.
 *
 * Press feedback uses pointer events: mouse events are synthesized late (or
 * not at all) under touch, so onMouseDown alone gives no tactile response.
 */
export function QuickAccessCard({ title, body, image, imagePosition = 'center', imageZoom = 1, tag, featured = false, onClick, style = {} }) {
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
        padding: 0,
        overflow: 'hidden',
        minHeight: 0,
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
      {/* The photo takes whatever height the text leaves, so the card never overflows. */}
      <div style={{ position: 'relative', flex: '1 1 0', minHeight: 0, width: '100%', overflow: 'hidden', backgroundColor: 'var(--punch-turquoise-soft)' }}>
        <img
          src={image}
          alt=""
          draggable={false}
          onError={swapToFallback}
          style={{ position: 'absolute', inset: 0, width: '100%', height: '100%', objectFit: 'cover', objectPosition: imagePosition, transform: `scale(${imageZoom})`, transformOrigin: 'right top' }}
        />
        {tag && (
          <span style={{ position: 'absolute', top: 12, right: 12, display: 'inline-flex', borderRadius: 999, backgroundColor: 'var(--punch-surface)' }}>
            <Tag variant={featured ? 'turquoise' : 'neutral'}>{tag}</Tag>
          </span>
        )}
      </div>

      <div style={{ padding: '14px 16px 16px 20px', width: '100%', boxSizing: 'border-box' }}>
        <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: 4, marginBottom: 6 }}>
          <div style={{ fontFamily: 'var(--punch-font-display)', fontSize: 19, fontWeight: 600, color: 'var(--punch-text)', whiteSpace: 'nowrap' }}>
            {title}
          </div>
          <span style={{ flex: 'none', display: 'inline-flex', transform: lift ? 'translateX(4px)' : 'translateX(0)', transition: 'transform 0.22s var(--punch-ease)' }}>
            <Icon name="chevron-right" size={20} color={featured ? 'var(--punch-turquoise-text)' : 'var(--punch-text-muted)'} />
          </span>
        </div>
        <div style={{ fontFamily: 'var(--punch-font-body)', fontSize: 15, fontWeight: 400, color: 'var(--punch-text-secondary)', lineHeight: 1.5, minHeight: '3em' }}>
          {body}
        </div>
      </div>
    </button>
  );
}
