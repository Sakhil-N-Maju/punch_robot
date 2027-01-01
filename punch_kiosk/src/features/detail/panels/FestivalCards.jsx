import React from 'react';
import { Icon } from '../../../components/core/Icon.jsx';
import { PillList } from '../DetailPanel.jsx';
import { brahma, ashwamedha } from '../../../data/festivals.js';

const display = 'var(--punch-font-display)';
const body = 'var(--punch-font-body)';

const card = {
  background: 'var(--punch-surface)', border: '1px solid var(--punch-border)',
  borderRadius: 'var(--punch-radius-panel)', overflow: 'hidden', boxShadow: 'var(--punch-shadow-panel)',
};

function Heading({ children }) {
  return <h3 style={{ margin: '34px 0 16px', fontFamily: display, fontSize: 22, fontWeight: 700, color: 'var(--punch-text)' }}>{children}</h3>;
}

function Bullets({ items }) {
  return (
    <ul style={{ margin: 0, padding: 0, listStyle: 'none', display: 'grid', gap: 10 }}>
      {items.map((item) => (
        <li key={item} style={{ display: 'flex', gap: 10, fontFamily: body, fontSize: 16, lineHeight: 1.4, color: 'var(--punch-text-secondary)' }}>
          <span aria-hidden="true" style={{ flex: 'none', width: 7, height: 7, marginTop: 8, borderRadius: '50%', background: 'var(--punch-turquoise)' }} />
          {item}
        </li>
      ))}
    </ul>
  );
}

function AskButton({ name, onAskPunch }) {
  return (
    <button
      type="button"
      onClick={() => onAskPunch?.(`What is ${name}?`)}
      style={{
        display: 'inline-flex', alignItems: 'center', justifyContent: 'center', gap: 10, minHeight: 64, padding: '0 28px',
        border: '1px solid var(--punch-turquoise-ring)', borderRadius: 'var(--punch-radius-button)', cursor: 'pointer',
        background: 'var(--punch-turquoise-soft)', color: 'var(--punch-turquoise-text)', fontFamily: body, fontSize: 18, fontWeight: 700,
      }}
    >
      <Icon name="sparkles" size={20} color="var(--punch-turquoise-text)" />
      Ask Punch about {name}
    </button>
  );
}

function Photo({ src, label, alt }) {
  const [missing, setMissing] = React.useState(false);
  if (missing) return null;
  return (
    <figure style={{ margin: 0, position: 'relative', height: 210, overflow: 'hidden', background: 'var(--punch-turquoise-tint)' }}>
      <img src={src} alt={alt || `${label} at Brahma`} loading="lazy" onError={() => setMissing(true)} style={{ width: '100%', height: '100%', objectFit: 'cover', display: 'block' }} />
      {label && <figcaption style={{
        position: 'absolute', inset: 'auto 0 0 0', padding: '34px 16px 12px', color: '#FFFFFF',
        background: 'linear-gradient(transparent, rgba(0,0,0,0.72))', fontFamily: body, fontSize: 16, fontWeight: 600,
      }}>
        {label}
      </figcaption>}
    </figure>
  );
}

export function BrahmaCard({ onAskPunch }) {
  const facts = [
    ['Held since', brahma.since],
    ['Runs for', brahma.length],
    ['Last held', brahma.last],
    ['Next dates', brahma.next || 'Ask at reception'],
  ];
  return (
    <section aria-label="Brahma" style={card}>
      <div style={{ padding: '36px 36px 32px', background: 'var(--punch-gradient-deep)', color: '#FFFFFF' }}>
        <div style={{ fontFamily: body, fontSize: 17, fontWeight: 600 }}>{brahma.kind}</div>
        <h2 style={{ margin: '6px 0 4px', fontFamily: display, fontSize: 64, fontWeight: 800, lineHeight: 1.05, letterSpacing: '-1px' }}>{brahma.name}</h2>
        <div style={{ fontFamily: 'var(--punch-font-serif)', fontSize: 24, fontStyle: 'italic' }}>{brahma.tagline}</div>
        <dl style={{ margin: '28px 0 0', display: 'grid', gridTemplateColumns: '0.8fr 0.8fr 1.5fr 1.2fr', gap: 20 }}>
          {facts.map(([label, value]) => (
            <div key={label}>
              <dt style={{ fontFamily: body, fontSize: 15 }}>{label}</dt>
              <dd style={{ margin: '4px 0 0', fontFamily: display, fontSize: 20, fontWeight: 700 }}>{value}</dd>
            </div>
          ))}
        </dl>
      </div>

      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(3, 1fr)', gap: 4, background: 'var(--punch-surface)', paddingTop: 4 }}>
        {brahma.photos.map((p) => <Photo key={p.src} {...p} />)}
      </div>

      <div style={{ padding: '30px 36px 36px' }}>
        <p style={{ margin: 0, fontFamily: body, fontSize: 19, lineHeight: 1.55, color: 'var(--punch-text)' }}>{brahma.about}</p>

        <Heading>What happened at {brahma.edition}</Heading>
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(3, 1fr)', gap: 16 }}>
          {brahma.days.map((d) => (
            <div key={d.day} style={{ padding: '20px 20px 22px', borderRadius: 20, background: 'var(--punch-turquoise-soft)' }}>
              <div style={{ marginBottom: 14, fontFamily: display, fontSize: 18, fontWeight: 700, color: 'var(--punch-turquoise-text)' }}>
                {d.day} <span style={{ fontWeight: 500 }}>· {d.date}</span>
              </div>
              <Bullets items={d.items} />
            </div>
          ))}
        </div>

        <Heading>Contests you can look out for</Heading>
        <PillList items={brahma.contests} />

        <Heading>Earlier editions</Heading>
        <div style={{ display: 'grid', gap: 12, marginBottom: 32 }}>
          {brahma.past.map((p) => (
            <div key={p.year} style={{ display: 'grid', gridTemplateColumns: '72px 1fr', gap: 12, fontFamily: body, fontSize: 17, lineHeight: 1.45 }}>
              <span style={{ fontFamily: display, fontWeight: 700, color: 'var(--punch-turquoise-text)' }}>{p.year}</span>
              <span style={{ color: 'var(--punch-text-secondary)' }}>{p.detail}</span>
            </div>
          ))}
        </div>

        <AskButton name="Brahma" onAskPunch={onAskPunch} />
      </div>
    </section>
  );
}

export function AshwamedhaCard({ onAskPunch }) {
  return (
    <section aria-label="Ashwamedha" style={{ ...card, marginTop: 24, display: 'grid', gridTemplateColumns: '300px 1fr' }}>
      <div style={{ background: '#000000', display: 'flex', alignItems: 'center' }}>
        <img src={ashwamedha.photo} alt="Ashwamedha horse logo" style={{ width: '100%', height: 260, objectFit: 'cover', display: 'block' }} />
      </div>
      <div style={{ padding: '30px 32px 32px' }}>
        <div style={{ fontFamily: body, fontSize: 16, fontWeight: 600, color: 'var(--punch-turquoise-text)' }}>{ashwamedha.kind}</div>
        <h2 style={{ margin: '4px 0 12px', fontFamily: display, fontSize: 34, fontWeight: 800, color: 'var(--punch-text)' }}>{ashwamedha.name}</h2>
        <p style={{ margin: '0 0 20px', fontFamily: body, fontSize: 17, lineHeight: 1.5, color: 'var(--punch-text)' }}>{ashwamedha.about}</p>
        <div style={{ marginBottom: 12, fontFamily: display, fontSize: 18, fontWeight: 700, color: 'var(--punch-text)' }}>{ashwamedha.edition} · {ashwamedha.last}</div>
        <Bullets items={ashwamedha.highlights} />
        {ashwamedha.next && <p style={{ margin: '16px 0 0', fontFamily: body, fontSize: 17, fontWeight: 700 }}>Next: {ashwamedha.next}</p>}
        <div style={{ marginTop: 24 }}><AskButton name="Ashwamedha" onAskPunch={onAskPunch} /></div>
      </div>
    </section>
  );
}
