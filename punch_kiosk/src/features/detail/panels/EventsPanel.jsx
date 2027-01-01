import React from 'react';
import { PANEL_PHOTOS } from '../../../data/photos.js';
import { DetailPanel } from '../DetailPanel.jsx';
import { PosterCard, PosterSection as Section } from '../PosterCard.jsx';
import { PhotoLightbox } from '../../../components/core/PhotoLightbox.jsx';
import { getCarouselSlides } from '../../../data/asietContent.js';
import { brahma, ashwamedha } from '../../../data/festivals.js';
import { FestivalSlides } from './FestivalCards.jsx';

// The website pads its news posters with white. card/ holds them trimmed.
const TRIMMED = /\/(ilead-2026|karate-2026|kirf-2025|patent-2026|sign2sound-2026|volleyball-2026)\.jpg$/;
const poster = (src) => (TRIMMED.test(src) ? src.replace('/events/', '/events/card/') : src);

const EventCard = ({ item, upcoming, onSelect }) => (
  <PosterCard
    image={item.image && poster(item.image)} icon={item.pillIcon} title={item.title} detail={item.sub} place={item.location}
    date={`${upcoming ? 'Upcoming · ' : ''}${item.dateLabel}`} onOpen={() => onSelect(item)}
  />
);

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
