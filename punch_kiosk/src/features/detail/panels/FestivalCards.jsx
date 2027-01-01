import React from 'react';
import { PhotoTile } from '../../../components/core/PhotoLightbox.jsx';
import { brahma, ashwamedha } from '../../../data/festivals.js';

const display = 'var(--punch-font-display)';
const body = 'var(--punch-font-body)';
const HEIGHT = { 1: 420, 2: 300, 3: 210 };

const card = {
  background: 'var(--punch-surface)', border: '1px solid var(--punch-border)',
  borderRadius: 'var(--punch-radius-panel)', overflow: 'hidden', boxShadow: 'var(--punch-shadow-panel)',
};

// rows: how many photos sit in each row, so a wide one can lead.
function Mosaic({ photos, rows, onOpen }) {
  const perRow = rows.flatMap((count) => Array(count).fill(count));
  return (
    <div style={{ display: 'grid', gridTemplateColumns: 'repeat(6, 1fr)', gap: 6 }}>
      {photos.map((p, i) => (
        <PhotoTile key={p.src} {...p} onOpen={() => onOpen(photos, i)} style={{ gridColumn: `span ${6 / perRow[i]}`, height: HEIGHT[perRow[i]] }} />
      ))}
    </div>
  );
}

export function BrahmaCard({ onOpen }) {
  const [year, setYear] = React.useState(brahma.editions[0].year);
  const edition = brahma.editions.find((e) => e.year === year);
  return (
    <section aria-label="Brahma" style={card}>
      <div style={{ padding: '32px 36px', background: 'var(--punch-gradient-deep)', color: '#FFFFFF' }}>
        <h2 style={{ margin: 0, fontFamily: display, fontSize: 64, fontWeight: 800, lineHeight: 1.05, letterSpacing: '-1px' }}>{brahma.name}</h2>
        <div style={{ margin: '4px 0 16px', fontFamily: 'var(--punch-font-serif)', fontSize: 24, fontStyle: 'italic' }}>{brahma.tagline}</div>
        <div style={{ fontFamily: body, fontSize: 19, lineHeight: 1.5 }}>
          {brahma.about} Held since {brahma.since}.{brahma.next && <strong> Next: {brahma.next}.</strong>}
        </div>
      </div>

      <div role="tablist" aria-label="Brahma by year" style={{ display: 'grid', gridTemplateColumns: `repeat(${brahma.editions.length}, 1fr)`, gap: 12, padding: '20px 24px' }}>
        {brahma.editions.map((e) => {
          const on = e.year === year;
          return (
            <button
              key={e.year} type="button" role="tab" aria-selected={on} onClick={() => setYear(e.year)}
              style={{
                minHeight: 68, borderRadius: 'var(--punch-radius-button)', cursor: 'pointer', fontFamily: display, fontSize: 22, fontWeight: 700,
                border: `1px solid ${on ? 'var(--punch-turquoise-text)' : 'var(--punch-turquoise-ring)'}`,
                background: on ? 'var(--punch-turquoise-text)' : 'var(--punch-turquoise-soft)', color: on ? '#FFFFFF' : 'var(--punch-turquoise-text)',
              }}
            >
              {e.year}
            </button>
          );
        })}
      </div>

      <Mosaic key={year} photos={edition.photos} rows={edition.rows} onOpen={onOpen} />

      <div style={{ padding: '24px 36px 30px', fontFamily: body }}>
        <div style={{ fontFamily: display, fontSize: 22, fontWeight: 700, color: 'var(--punch-text)' }}>{edition.date || `Brahma ${edition.year}`}</div>
        <div style={{ marginTop: 6, fontSize: 18, lineHeight: 1.5, color: 'var(--punch-text-secondary)' }}>{edition.detail}</div>
      </div>
    </section>
  );
}

export function AshwamedhaCard({ onOpen }) {
  const [sign, robot] = ashwamedha.photos;
  return (
    <section aria-label="Ashwamedha" style={{ ...card, marginTop: 24 }}>
      <div style={{ display: 'grid', gridTemplateColumns: '2.2fr 1fr', gap: 6 }}>
        <PhotoTile {...sign} caption={false} onOpen={() => onOpen(ashwamedha.photos, 0)} style={{ height: 380 }} />
        <PhotoTile {...robot} onOpen={() => onOpen(ashwamedha.photos, 1)} style={{ height: 380 }} />
      </div>
      <div style={{ padding: '24px 36px 30px', fontFamily: body }}>
        <h2 style={{ margin: 0, fontFamily: display, fontSize: 36, fontWeight: 800, color: 'var(--punch-text)' }}>{ashwamedha.name}</h2>
        <div style={{ marginTop: 6, fontSize: 18, lineHeight: 1.5, color: 'var(--punch-text-secondary)' }}>
          {ashwamedha.kind}. {ashwamedha.about} Last held on {ashwamedha.last}.{ashwamedha.next && <strong> Next: {ashwamedha.next}.</strong>}
        </div>
      </div>
    </section>
  );
}
