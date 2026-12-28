import React from 'react';
import { PANEL_PHOTOS } from '../../data/photos.js';
import { QuickAccessCard } from '../../components/cards/QuickAccessCard.jsx';

const QUICK_CARDS = [
  { title: 'Academics & Programs', body: 'B.Tech, M.Tech, MBA, MCA & PhD departments', image: PANEL_PHOTOS.academics, imagePosition: 'center', tag: 'PROGRAMS', panel: 'academics' },
  { title: 'Campus Life', body: 'Library, hostels, clubs & innovation centers', image: PANEL_PHOTOS.campus, imagePosition: 'center', tag: 'EXPLORE', panel: 'campus' },
  { title: 'About & Directory', body: 'Leadership, accreditations & contact numbers', image: PANEL_PHOTOS.about, imagePosition: 'center', tag: 'ASIET', panel: 'about' },
  { title: 'Events & News', body: "What's happening on campus right now", image: PANEL_PHOTOS.events, imagePosition: 'center', tag: 'UPCOMING', panel: 'events' },
  { title: 'Admissions', body: '2026 counselling & how to apply', image: PANEL_PHOTOS.admissions, imagePosition: 'center 60%', tag: 'JOIN US', panel: 'admissions' },
  { title: 'Placements & Training', body: 'Campus drives, major recruiters & career cell', image: PANEL_PHOTOS.placement, imagePosition: 'center 30%', tag: 'CAREERS', panel: 'placement' },
];

export function QuickAccess({ onOpenPanel }) {
  return (
    <section style={{ height: 660, flex: 'none', padding: '32px 56px', position: 'relative', zIndex: 1 }}>
      <div style={{ fontFamily: 'var(--punch-font-mono)', fontSize: 12, fontWeight: 700, letterSpacing: '2px', color: 'var(--punch-text-muted)', marginBottom: 20 }}>QUICK ACCESS</div>
      <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr 1fr', gridTemplateRows: '1fr 1fr', gap: 16, height: 540 }}>
        {QUICK_CARDS.map((c) => (
          <QuickAccessCard key={c.title} title={c.title} body={c.body} image={c.image} imagePosition={c.imagePosition} imageZoom={c.imageZoom} tag={c.tag}
            featured={c.featured}
            onClick={() => onOpenPanel(c.panel)} style={{ height: '100%' }} />
        ))}
      </div>
    </section>
  );
}
