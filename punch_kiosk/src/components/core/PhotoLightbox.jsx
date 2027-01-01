import React from 'react';
import { Icon } from './Icon.jsx';

const round = {
  width: 72, height: 72, flex: 'none', borderRadius: '50%', border: '1px solid rgba(255,255,255,0.28)',
  background: 'rgba(255,255,255,0.14)', cursor: 'pointer', display: 'inline-flex', alignItems: 'center', justifyContent: 'center',
};

/** A photo at full size over the screen. photos: [{ src, label, note }] */
export function PhotoLightbox({ photos, start = 0, onClose }) {
  const [at, setAt] = React.useState(start);
  const photo = photos[at];
  const step = (by) => setAt((at + by + photos.length) % photos.length);
  return (
    <div
      role="dialog" aria-modal="true" aria-label={photo.label} onClick={onClose}
      style={{ position: 'absolute', inset: 0, zIndex: 20, background: 'rgba(10,10,10,0.9)', display: 'flex', flexDirection: 'column', padding: 40, color: '#FFFFFF', fontFamily: 'var(--punch-font-body)' }}
    >
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 16 }}>
        <div style={{ fontFamily: 'var(--punch-font-display)', fontSize: 24, fontWeight: 700 }}>{photo.label}</div>
        <button type="button" onClick={onClose} aria-label="Close photo" style={round}><Icon name="x" size={28} color="#FFFFFF" /></button>
      </div>
      <div style={{ flex: 1, minHeight: 0, display: 'flex', alignItems: 'center', justifyContent: 'center', margin: '24px 0' }}>
        <img src={photo.src} alt={photo.label} onClick={(e) => e.stopPropagation()} style={{ width: '100%', maxHeight: '100%', objectFit: 'contain', borderRadius: 16 }} />
      </div>
      {photo.note && <div style={{ textAlign: 'center', fontSize: 18 }}>{photo.note}</div>}
      {photos.length > 1 && (
        <div onClick={(e) => e.stopPropagation()} style={{ display: 'flex', alignItems: 'center', justifyContent: 'center', gap: 32 }}>
          <button type="button" onClick={() => step(-1)} aria-label="Previous photo" style={round}><Icon name="arrow-left" size={28} color="#FFFFFF" /></button>
          <span style={{ fontSize: 20, minWidth: 70, textAlign: 'center' }}>{at + 1} of {photos.length}</span>
          <button type="button" onClick={() => step(1)} aria-label="Next photo" style={{ ...round, transform: 'scaleX(-1)' }}><Icon name="arrow-left" size={28} color="#FFFFFF" /></button>
        </div>
      )}
    </div>
  );
}

/** One tappable photo. Disappears if the file is missing. */
export function PhotoTile({ src, label, onOpen, style = {}, caption = true, position = 'center' }) {
  const [missing, setMissing] = React.useState(false);
  if (missing) return null;
  return (
    <button
      type="button" onClick={onOpen} aria-label={`See photo: ${label}`}
      style={{ position: 'relative', padding: 0, border: 'none', overflow: 'hidden', cursor: 'pointer', background: 'var(--punch-turquoise-tint)', ...style }}
    >
      <img src={src} alt={label} onError={() => setMissing(true)} style={{ width: '100%', height: '100%', objectFit: 'cover', objectPosition: position, display: 'block' }} />
      {caption && (
        <span style={{
          position: 'absolute', inset: 'auto 0 0 0', padding: '30px 14px 10px', color: '#FFFFFF', textAlign: 'left',
          background: 'linear-gradient(transparent, rgba(0,0,0,0.75))', fontFamily: 'var(--punch-font-body)', fontSize: 16, fontWeight: 600,
        }}>
          {label}
        </span>
      )}
    </button>
  );
}
