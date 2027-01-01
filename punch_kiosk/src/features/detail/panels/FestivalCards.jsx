import React from 'react';
import { Icon } from '../../../components/core/Icon.jsx';
import { PhotoTile } from '../../../components/core/PhotoLightbox.jsx';
import { brahma, ashwamedha } from '../../../data/festivals.js';

const display = 'var(--punch-font-display)';
const body = 'var(--punch-font-body)';
const SWIPE = 70; // px, sideways

const card = {
  background: 'var(--punch-surface)', border: '1px solid var(--punch-border)',
  borderRadius: 'var(--punch-radius-panel)', overflow: 'hidden', boxShadow: 'var(--punch-shadow-panel)',
};

// The large photo with the title written over it.
function Hero({ photo, title, sub, height, onOpen, children }) {
  return (
    <div style={{ position: 'relative', height }}>
      <PhotoTile {...photo} caption={false} onOpen={onOpen} style={{ width: '100%', height: '100%', display: 'block' }} />
      <div style={{ position: 'absolute', inset: 'auto 0 0 0', padding: '110px 36px 26px', pointerEvents: 'none', color: '#FFFFFF', background: 'linear-gradient(transparent, rgba(0,0,0,0.82))' }}>
        <h2 style={{ margin: 0, fontFamily: display, fontSize: 52, fontWeight: 800, lineHeight: 1.1 }}>{title}</h2>
        {sub && <div style={{ marginTop: 4, fontFamily: body, fontSize: 21, fontWeight: 600 }}>{sub}</div>}
      </div>
      {children}
    </div>
  );
}

function Highlights({ items, columns = 2 }) {
  return (
    <dl style={{ margin: 0, display: 'grid', gridTemplateColumns: `repeat(${columns}, 1fr)`, gap: '24px 36px' }}>
      {items.map(([title, text]) => (
        <div key={title}>
          <dt style={{ fontFamily: display, fontSize: 20, fontWeight: 700, color: 'var(--punch-turquoise-text)' }}>{title}</dt>
          <dd style={{ margin: '4px 0 0', fontFamily: body, fontSize: 18, lineHeight: 1.45, color: 'var(--punch-text)' }}>{text}</dd>
        </div>
      ))}
    </dl>
  );
}

function Arrow({ side, label, onClick }) {
  return (
    <button
      type="button" aria-label={label} onClick={onClick}
      style={{
        position: 'absolute', top: '50%', [side]: 20, width: 72, height: 72, marginTop: -36, borderRadius: '50%', cursor: 'pointer',
        display: 'inline-flex', alignItems: 'center', justifyContent: 'center', border: 'none', background: 'rgba(255,255,255,0.92)', boxShadow: '0 4px 16px rgba(0,0,0,0.3)',
      }}
    >
      <Icon name={side === 'left' ? 'chevron-left' : 'chevron-right'} size={34} color="var(--punch-turquoise-text)" />
    </button>
  );
}

export function BrahmaCard({ onOpen }) {
  const { editions } = brahma;
  const [at, setAt] = React.useState(0);
  const [from, setFrom] = React.useState(1); // the side the new slide comes in from
  const touch = React.useRef(null);
  const swiped = React.useRef(false);
  const edition = editions[at];

  const go = (next) => {
    if (next < 0 || next >= editions.length || next === at) return;
    setFrom(next > at ? 1 : -1);
    setAt(next);
  };
  const release = (e) => {
    const start = touch.current;
    touch.current = null;
    if (!start) return;
    const dx = e.clientX - start.x;
    if (Math.abs(dx) < SWIPE || Math.abs(dx) < 1.5 * Math.abs(e.clientY - start.y)) return;
    swiped.current = true;
    window.setTimeout(() => { swiped.current = false; }, 50);
    go(at + (dx < 0 ? 1 : -1));
  };

  return (
    <section aria-label="Brahma">
      <h2 style={{ margin: 0, fontFamily: display, fontSize: 46, fontWeight: 800, color: 'var(--punch-text)' }}>{brahma.name}</h2>
      <p style={{ margin: '4px 0 22px', fontFamily: body, fontSize: 20, lineHeight: 1.5, color: 'var(--punch-text-secondary)' }}>
        “{brahma.tagline}”. {brahma.about} Held since {brahma.since}.{brahma.next && <strong> Next: {brahma.next}.</strong>}
      </p>

      <div role="tablist" aria-label="Brahma by year" style={{ display: 'grid', gridTemplateColumns: `repeat(${editions.length}, 1fr)`, borderBottom: '2px solid var(--punch-border)', marginBottom: 22 }}>
        {editions.map((e, i) => (
          <button
            key={e.year} type="button" role="tab" aria-selected={i === at} onClick={() => go(i)}
            style={{
              minHeight: 68, marginBottom: -2, background: 'none', border: 'none', cursor: 'pointer', fontFamily: display, fontSize: 24, fontWeight: 700,
              borderBottom: `5px solid ${i === at ? 'var(--punch-turquoise-text)' : 'transparent'}`,
              color: i === at ? 'var(--punch-turquoise-text)' : 'var(--punch-text-muted)',
            }}
          >
            {e.year}
          </button>
        ))}
      </div>

      <div
        style={{ ...card, touchAction: 'pan-y' }}
        onPointerDown={(e) => { touch.current = { x: e.clientX, y: e.clientY }; }}
        onPointerUp={release}
        onPointerCancel={() => { touch.current = null; }}
        onDragStart={(e) => e.preventDefault()}
        // The end of a swipe is not a tap on the photo under it.
        onClickCapture={(e) => { if (swiped.current) { e.stopPropagation(); e.preventDefault(); } }}
      >
        <div key={edition.year} style={{ '--slide-from': `${from * 80}px`, animation: 'slideIn 0.35s var(--punch-ease)' }}>
          <Hero photo={edition.photos[0]} title={`Brahma ${edition.year}`} sub={edition.date} height={520} onOpen={() => onOpen(edition.photos, 0)}>
            {at > 0 && <Arrow side="left" label={`Brahma ${editions[at - 1].year}`} onClick={() => go(at - 1)} />}
            {at < editions.length - 1 && <Arrow side="right" label={`Brahma ${editions[at + 1].year}`} onClick={() => go(at + 1)} />}
          </Hero>
          <div style={{ padding: '32px 36px 34px' }}>
            <Highlights items={edition.highlights} />
            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(3, 1fr)', gap: 14, marginTop: 32 }}>
              {edition.photos.slice(1).map((p, i) => (
                <PhotoTile key={p.src} {...p} onOpen={() => onOpen(edition.photos, i + 1)} style={{ height: 196, borderRadius: 16 }} />
              ))}
            </div>
          </div>
        </div>
      </div>
    </section>
  );
}

export function AshwamedhaCard({ onOpen }) {
  const [sign, robot] = ashwamedha.photos;
  return (
    <section aria-label="Ashwamedha" style={{ marginTop: 56 }}>
      <h2 style={{ margin: 0, fontFamily: display, fontSize: 46, fontWeight: 800, color: 'var(--punch-text)' }}>{ashwamedha.name}</h2>
      <p style={{ margin: '4px 0 22px', fontFamily: body, fontSize: 20, lineHeight: 1.5, color: 'var(--punch-text-secondary)' }}>
        Our {ashwamedha.kind.toLowerCase()}. {ashwamedha.about}{ashwamedha.next && <strong> Next: {ashwamedha.next}.</strong>}
      </p>
      <div style={card}>
        <PhotoTile {...sign} caption={false} onOpen={() => onOpen(ashwamedha.photos, 0)} style={{ width: '100%', height: 440, display: 'block' }} />
        <div style={{ padding: 36, display: 'grid', gridTemplateColumns: '300px 1fr', gap: 36, alignItems: 'center' }}>
          <PhotoTile {...robot} onOpen={() => onOpen(ashwamedha.photos, 1)} style={{ height: 340, borderRadius: 16 }} />
          <div>
            <div style={{ marginBottom: 22, fontFamily: display, fontSize: 26, fontWeight: 800, color: 'var(--punch-text)' }}>{ashwamedha.last}</div>
            <Highlights items={ashwamedha.highlights} columns={1} />
          </div>
        </div>
      </div>
    </section>
  );
}
