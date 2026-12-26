import React from 'react';
import { Chip } from '../../components/feedback/Chip.jsx';

const TOPIC_CHIPS = [
  { label: 'Campus Map', icon: 'map-pin', panel: 'map' },
  { label: 'Events', icon: 'calendar', panel: 'events' },
  { label: 'Programs', icon: 'graduation-cap', panel: 'academics' },
  { label: 'Admissions', icon: 'clipboard-list', panel: 'admissions' },
  { label: 'Grievance', icon: 'message-square-warning', panel: 'grievance' },
];

function greetingForHour(hour) {
  if (hour < 12) return 'Good Morning, ASIET!';
  if (hour < 17) return 'Good Afternoon, ASIET!';
  return 'Good Evening, ASIET!';
}

export function Greeting({ onOpenPanel, now, greeting }) {
  // Personalisation is opt-in per Emotion/'s consented-enrolment posture
  // (Emotion/README.md "Consent policy") and only ever for a `known`
  // greeting -- an `anonymous` one (unknown/disabled/unavailable/no
  // camera) leaves the default time-of-day greeting untouched, which is
  // already the warm, generic greeting Emotion/README.md's consumer rule 2
  // calls for. See useFaceGreeting.js for how long `greeting` stays set.
  const personalized = greeting?.status === 'known' && !!greeting.name;
  const eyebrow = personalized ? 'WELCOME BACK' : 'HELLO THERE';
  const headline = personalized ? `Hello, ${greeting.name}!` : greetingForHour(now.getHours());

  return (
    <section style={{ height: 340, flex: 'none', padding: '40px 56px', position: 'relative', zIndex: 1, overflow: 'hidden' }}>
      <div style={{ position: 'relative', zIndex: 1 }}>
        <div style={{ fontFamily: 'var(--punch-font-mono)', fontSize: 12, fontWeight: 700, letterSpacing: '2px', color: 'var(--punch-text-muted)' }}>{eyebrow}</div>
        <h1
          key={headline}
          style={{
            fontFamily: 'var(--punch-font-serif)', fontSize: 52, fontWeight: 700, letterSpacing: '-0.6px',
            color: 'var(--punch-text)', margin: '8px 0 4px', animation: 'fadeInUp 0.4s ease both',
            maxWidth: 730, // a long name wraps instead of running under Punch's cloud
          }}
        >
          {headline}
        </h1>
        <div style={{ fontFamily: 'var(--punch-font-body)', fontSize: 26, fontWeight: 400, color: 'var(--punch-text-secondary)' }}>
          How can I help you today?
        </div>
        <div style={{ display: 'flex', gap: 12, marginTop: 24, flexWrap: 'wrap' }}>
          {TOPIC_CHIPS.map((c, i) => (
            <div key={c.label} style={{ animation: `chipStagger 0.5s ease both`, animationDelay: `${i * 0.08}s` }}>
              <Chip label={c.label} icon={c.icon} onClick={() => onOpenPanel(c.panel)} />
            </div>
          ))}
        </div>
        <div style={{ height: 1, marginTop: 24, background: 'var(--punch-gradient-divider)' }} />
      </div>
    </section>
  );
}
