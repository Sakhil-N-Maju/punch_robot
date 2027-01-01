import React from 'react';
import { Icon } from '../../components/core/Icon.jsx';

const IMAGE_HEIGHT = 440;

// Pictures come in every shape. Each is shown whole in a frame of one size, over
// a blurred copy of itself. Without a picture, the frame holds an icon.
function Frame({ image, title, icon }) {
  const [missing, setMissing] = React.useState(false);
  const fill = { position: 'absolute', inset: 0, width: '100%', height: '100%' };
  if (!image || missing) {
    return (
      <div style={{ height: IMAGE_HEIGHT, display: 'flex', alignItems: 'center', justifyContent: 'center', background: 'var(--punch-gradient-deep)' }}>
        <Icon name={icon} size={110} tile={170} color="#FFFFFF" />
      </div>
    );
  }
  return (
    <div style={{ position: 'relative', height: IMAGE_HEIGHT, overflow: 'hidden', background: 'var(--punch-turquoise-tint)' }}>
      <img src={image} alt="" aria-hidden="true" style={{ ...fill, objectFit: 'cover', filter: 'blur(22px) brightness(0.8)', transform: 'scale(1.15)' }} />
      <img src={image} alt={title} onError={() => setMissing(true)} style={{ ...fill, padding: 14, objectFit: 'contain' }} />
    </div>
  );
}

/** A picture with its date, title and one line of text. Tapping it calls onOpen. */
export function PosterCard({ image, icon = 'trophy', date, title, detail, place, onOpen }) {
  const Box = image ? 'button' : 'div';
  return (
    <Box
      {...(image ? { type: 'button', onClick: onOpen } : {})}
      style={{
        display: 'flex', flexDirection: 'column', padding: 0, overflow: 'hidden', textAlign: 'left', cursor: image ? 'pointer' : 'default',
        background: 'var(--punch-surface)', border: '1px solid var(--punch-border)', borderRadius: 24, boxShadow: 'var(--punch-shadow-card)',
      }}
    >
      <div style={{ width: '100%', flex: 'none' }}><Frame image={image} title={title} icon={icon} /></div>
      <div style={{ padding: '22px 24px 26px', flex: 1, display: 'flex', flexDirection: 'column', fontFamily: 'var(--punch-font-body)' }}>
        {date && <div style={{ marginBottom: 6, fontSize: 16, fontWeight: 700, color: 'var(--punch-turquoise-text)' }}>{date}</div>}
        <div style={{ marginBottom: 8, fontFamily: 'var(--punch-font-display)', fontSize: 21, fontWeight: 700, lineHeight: 1.3, color: 'var(--punch-text)' }}>{title}</div>
        {detail && <div style={{ fontSize: 17, lineHeight: 1.45, color: 'var(--punch-text-secondary)' }}>{detail}</div>}
        {place && <div style={{ marginTop: 'auto', paddingTop: 10, fontSize: 16, color: 'var(--punch-text-secondary)' }}>{place}</div>}
      </div>
    </Box>
  );
}

/** A heading with cards below it, two in a row. */
export function PosterSection({ title, children }) {
  return (
    <section aria-label={title} style={{ marginTop: 60 }}>
      <h2 style={{ margin: '0 0 22px', fontFamily: 'var(--punch-font-display)', fontSize: 40, fontWeight: 800, color: 'var(--punch-text)' }}>{title}</h2>
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(2, minmax(0, 1fr))', gap: 20 }}>{children}</div>
    </section>
  );
}
