import React from 'react';
import { PhotoTile } from '../../../components/core/PhotoLightbox.jsx';
import { brahma, ashwamedha } from '../../../data/festivals.js';

const display = 'var(--punch-font-display)';
const body = 'var(--punch-font-body)';
const GAP = 14;
const tile = { borderRadius: 28, overflow: 'hidden', minWidth: 0 };

function Bento({ layout, row = 176, children }) {
  return (
    <div style={{ display: 'grid', gap: GAP, gridTemplateColumns: 'repeat(4, 1fr)', gridAutoRows: row, gridTemplateAreas: layout.map((r) => `"${r}"`).join(' ') }}>
      {children}
    </div>
  );
}

function TextTile({ area, dark = false, children }) {
  return (
    <div style={{
      ...tile, gridArea: area, padding: '22px 28px', display: 'flex', flexDirection: 'column', justifyContent: 'center', fontFamily: body,
      background: dark ? 'var(--punch-gradient-deep)' : 'var(--punch-turquoise-soft)',
      border: dark ? 'none' : '1px solid var(--punch-turquoise-ring)', color: dark ? '#FFFFFF' : 'var(--punch-text)',
    }}>
      {children}
    </div>
  );
}

const photoTiles = (photos, onOpen) => photos.map((p, i) => (
  <PhotoTile key={p.src} {...p} onOpen={() => onOpen(photos, i)} style={{ ...tile, gridArea: 'abcdefgh'[i] }} />
));

export function BrahmaCard({ onOpen }) {
  const [year, setYear] = React.useState(brahma.editions[0].year);
  const edition = brahma.editions.find((e) => e.year === year);
  return (
    <section aria-label="Brahma" style={{ display: 'grid', gap: GAP }}>
      <div style={{ ...tile, padding: '30px 36px', background: 'var(--punch-gradient-deep)', color: '#FFFFFF' }}>
        <h2 style={{ margin: 0, fontFamily: display, fontSize: 64, fontWeight: 800, lineHeight: 1.05, letterSpacing: '-1px' }}>{brahma.name}</h2>
        <div style={{ margin: '4px 0 14px', fontFamily: 'var(--punch-font-serif)', fontSize: 24, fontStyle: 'italic' }}>{brahma.tagline}</div>
        <div style={{ fontFamily: body, fontSize: 19, lineHeight: 1.5 }}>
          {brahma.about} Held since {brahma.since}.{brahma.next && <strong> Next: {brahma.next}.</strong>}
        </div>
      </div>

      <div role="tablist" aria-label="Brahma by year" style={{ display: 'grid', gridTemplateColumns: `repeat(${brahma.editions.length}, 1fr)`, gap: GAP }}>
        {brahma.editions.map((e) => {
          const on = e.year === year;
          return (
            <button
              key={e.year} type="button" role="tab" aria-selected={on} onClick={() => setYear(e.year)}
              style={{
                minHeight: 72, borderRadius: 24, cursor: 'pointer', fontFamily: display, fontSize: 22, fontWeight: 700,
                border: `1px solid ${on ? 'var(--punch-turquoise-text)' : 'var(--punch-turquoise-ring)'}`,
                background: on ? 'var(--punch-turquoise-text)' : 'var(--punch-turquoise-soft)', color: on ? '#FFFFFF' : 'var(--punch-turquoise-text)',
              }}
            >
              {e.year}
            </button>
          );
        })}
      </div>

      <Bento key={year} layout={edition.layout}>
        {photoTiles(edition.photos, onOpen)}
        <TextTile area="D" dark>
          <div style={{ fontFamily: display, fontSize: 32, fontWeight: 800, lineHeight: 1.2 }}>{edition.date || `Brahma ${edition.year}`}</div>
        </TextTile>
        <TextTile area="T">
          <div style={{ fontSize: 19, fontWeight: 600, lineHeight: 1.45 }}>{edition.detail}</div>
        </TextTile>
      </Bento>
    </section>
  );
}

export function AshwamedhaCard({ onOpen }) {
  return (
    <section aria-label="Ashwamedha" style={{ marginTop: 48 }}>
      <Bento layout={['a a a b', 'a a a b', 'T T T b']} row={184}>
        {photoTiles(ashwamedha.photos, onOpen)}
        <TextTile area="T" dark>
          <h2 style={{ margin: 0, fontFamily: display, fontSize: 38, fontWeight: 800 }}>{ashwamedha.name}</h2>
          <div style={{ marginTop: 6, fontSize: 18, lineHeight: 1.45 }}>
            {ashwamedha.kind}. {ashwamedha.about} Last held on {ashwamedha.last}.{ashwamedha.next && <strong> Next: {ashwamedha.next}.</strong>}
          </div>
        </TextTile>
      </Bento>
    </section>
  );
}
