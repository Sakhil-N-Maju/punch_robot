import React from 'react';
import { QuickAccessCard } from '../../components/cards/QuickAccessCard.jsx';

const QUICK_CARDS = [
  { title: 'Academics & Programs', body: 'B.Tech, M.Tech, MBA, MCA & PhD departments', icon: 'graduation-cap', tag: 'PROGRAMS', panel: 'academics' },
  { title: 'Campus Life', body: 'Library, hostels, clubs & innovation centers', icon: 'map-pin', tag: 'EXPLORE', panel: 'campus' },
  { title: 'About & Directory', body: 'Leadership, accreditations & contact numbers', icon: 'building-2', tag: 'ASIET', panel: 'about' },
  { title: 'Events & News', body: "What's happening on campus right now", icon: 'calendar', tag: 'UPCOMING', panel: 'events' },
  { title: 'Admissions', body: '2026 counselling & how to apply', icon: 'clipboard-list', tag: 'JOIN US', panel: 'admissions' },
  { title: 'Placements & Training', body: 'Campus drives, major recruiters & career cell', icon: 'briefcase', tag: 'CAREERS', panel: 'placement' },
];

// Nobody hovers on a touchscreen, so the icons take turns moving on their own:
// one every 1.5 s (the length of one movement), then a short rest.
const TURN_MS = 1500;
const TURNS = QUICK_CARDS.length + 2;

export function QuickAccess({ onOpenPanel }) {
  const [turn, setTurn] = React.useState(QUICK_CARDS.length);
  React.useEffect(() => {
    const id = setInterval(() => setTurn((t) => (t + 1) % TURNS), TURN_MS);
    return () => clearInterval(id);
  }, []);

  return (
    <section style={{ height: 660, flex: 'none', padding: '32px 56px', position: 'relative', zIndex: 1 }}>
      <div style={{ fontFamily: 'var(--punch-font-mono)', fontSize: 12, fontWeight: 700, letterSpacing: '2px', color: 'var(--punch-text-muted)', marginBottom: 20 }}>QUICK ACCESS</div>
      <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr 1fr', gridTemplateRows: '1fr 1fr', gap: 16, height: 540 }}>
        {QUICK_CARDS.map((c, i) => (
          <QuickAccessCard key={c.title} title={c.title} body={c.body} icon={c.icon} tag={c.tag}
            iconPlay={turn === i} featured={c.featured}
            onClick={() => onOpenPanel(c.panel)} style={{ height: '100%' }} />
        ))}
      </div>
    </section>
  );
}
