import React from 'react';
import { PANEL_PHOTOS } from '../../../data/photos.js';
import { DetailPanel } from '../DetailPanel.jsx';
import { Icon } from '../../../components/core/Icon.jsx';
import { PhotoLightbox } from '../../../components/core/PhotoLightbox.jsx';
import { getCarouselSlides } from '../../../data/asietContent.js';
import { brahma, ashwamedha } from '../../../data/festivals.js';
import { FestivalSlides } from './FestivalCards.jsx';

const IMAGE_HEIGHT = 440;

// The website pads its news posters with white. card/ holds them trimmed.
const TRIMMED = /\/(ilead-2026|karate-2026|kirf-2025|patent-2026|sign2sound-2026|volleyball-2026)\.jpg$/;
const poster = (src) => (TRIMMED.test(src) ? src.replace('/events/', '/events/card/') : src);

// Posters come in every shape. Each is shown whole in a frame of one size, over
// a blurred copy of itself. Without a poster, the frame holds the item's icon.
function Frame({ item }) {
  const [missing, setMissing] = React.useState(false);
  const fill = { position: 'absolute', inset: 0, width: '100%', height: '100%' };
  if (!item.image || missing) {
    return (
      <div style={{ height: IMAGE_HEIGHT, display: 'flex', alignItems: 'center', justifyContent: 'center', background: 'var(--punch-gradient-deep)' }}>
        <Icon name={item.pillIcon} size={110} tile={170} color="#FFFFFF" />
      </div>
    );
  }
  const src = poster(item.image);
  return (
    <div style={{ position: 'relative', height: IMAGE_HEIGHT, overflow: 'hidden', background: 'var(--punch-turquoise-tint)' }}>
      <img src={src} alt="" aria-hidden="true" style={{ ...fill, objectFit: 'cover', filter: 'blur(22px) brightness(0.8)', transform: 'scale(1.15)' }} />
      <img src={src} alt={item.title} onError={() => setMissing(true)} style={{ ...fill, padding: 14, objectFit: 'contain' }} />
    </div>
  );
}

function EventCard({ item, upcoming, onSelect }) {
  const hasPoster = Boolean(item.image);
  const Box = hasPoster ? 'button' : 'div';
  return (
    <Box
      {...(hasPoster ? { type: 'button', onClick: () => onSelect(item) } : {})}
      style={{
        display: 'flex', flexDirection: 'column', padding: 0, overflow: 'hidden', textAlign: 'left', cursor: hasPoster ? 'pointer' : 'default',
        background: 'var(--punch-surface)', border: '1px solid var(--punch-border)', borderRadius: 24, boxShadow: 'var(--punch-shadow-card)',
      }}
    >
      <div style={{ width: '100%', flex: 'none' }}><Frame item={item} /></div>
      <div style={{ padding: '22px 24px 26px', flex: 1, display: 'flex', flexDirection: 'column', fontFamily: 'var(--punch-font-body)' }}>
        <div style={{ fontSize: 16, fontWeight: 700, color: 'var(--punch-turquoise-text)' }}>{upcoming ? 'Upcoming · ' : ''}{item.dateLabel}</div>
        <div style={{ margin: '6px 0 8px', fontFamily: 'var(--punch-font-display)', fontSize: 21, fontWeight: 700, lineHeight: 1.3, color: 'var(--punch-text)' }}>{item.title}</div>
        <div style={{ fontSize: 17, lineHeight: 1.45, color: 'var(--punch-text-secondary)' }}>{item.sub}</div>
        {item.location && <div style={{ marginTop: 'auto', paddingTop: 10, fontSize: 16, color: 'var(--punch-text-secondary)' }}>{item.location}</div>}
      </div>
    </Box>
  );
}

function Section({ title, children }) {
  return (
    <section aria-label={title} style={{ marginTop: 60 }}>
      <h2 style={{ margin: '0 0 22px', fontFamily: 'var(--punch-font-display)', fontSize: 40, fontWeight: 800, color: 'var(--punch-text)' }}>{title}</h2>
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(2, minmax(0, 1fr))', gap: 20 }}>{children}</div>
    </section>
  );
}

export function EventsPanel({ onBack, onAskPunch }) {
  const [now] = React.useState(() => new Date());
  const slides = React.useMemo(() => getCarouselSlides(now), [now]);
  const eventItems = slides.filter((s) => s.kind === 'event'); // upcoming first, then the latest
  const newsItems = slides.filter((s) => s.kind === 'news').sort((a, b) => new Date(b.date) - new Date(a.date));
  const [lightbox, setLightbox] = React.useState(null);
  const openPhotos = (photos, start) => setLightbox({ photos, start });
  const openPoster = (e) => openPhotos([{ src: poster(e.image), label: e.title, note: `${e.sub} · ${e.dateLabel}` }], 0);

  return (
    <div style={{ width: 1080, height: 1920, position: 'relative', overflow: 'hidden' }}>
      <DetailPanel title="Events & News" subtitle="Brahma, Ashwamedha, workshops & campus news" icon="calendar" image={PANEL_PHOTOS.events} onBack={onBack} onAskPunch={onAskPunch}>
        <FestivalSlides fest={brahma} intro={`“${brahma.tagline}”. ${brahma.about} Held since ${brahma.since}.`} onOpen={openPhotos} />
        <div style={{ height: 60 }} />
        <FestivalSlides fest={ashwamedha} intro={`Our ${ashwamedha.kind.toLowerCase()}. ${ashwamedha.about}`} onOpen={openPhotos} />

        <Section title="Events">
          {eventItems.map((e) => <EventCard key={e.id} item={e} upcoming={new Date(e.date) >= now} onSelect={openPoster} />)}
        </Section>
        <Section title="News & Achievements">
          {newsItems.map((n) => <EventCard key={n.id} item={n} onSelect={openPoster} />)}
        </Section>
      </DetailPanel>

      {lightbox && <PhotoLightbox {...lightbox} onClose={() => setLightbox(null)} />}
    </div>
  );
}
