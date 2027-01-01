import React from 'react';
import { PANEL_PHOTOS } from '../../../data/photos.js';
import { DetailPanel, SectionLabel, InfoCard } from '../DetailPanel.jsx';
import { Icon } from '../../../components/core/Icon.jsx';
import { PhotoLightbox } from '../../../components/core/PhotoLightbox.jsx';
import { Tag } from '../../../components/feedback/Tag.jsx';
import { getCarouselSlides } from '../../../data/asietContent.js';
import { BrahmaCard, AshwamedhaCard } from './FestivalCards.jsx';

function EventPhotoCard({ item, onSelect }) {
  const [imgErr, setImgErr] = React.useState(false);
  const [hover, setHover] = React.useState(false);

  if (!item.image || imgErr) {
    return (
      <InfoCard
        icon={item.pillIcon}
        label={item.title}
        detail={`${item.sub} · ${item.dateLabel}${item.location ? ' · ' + item.location : ''}`}
      />
    );
  }

  return (
    <button
      type="button"
      onClick={() => onSelect(item)}
      onMouseEnter={() => setHover(true)}
      onMouseLeave={() => setHover(false)}
      style={{
        display: 'flex', flexDirection: 'column', textAlign: 'left', padding: 0, overflow: 'hidden',
        background: hover ? 'var(--punch-turquoise-soft)' : 'var(--punch-surface)',
        border: `1px solid ${hover ? 'var(--punch-turquoise-ring)' : 'var(--punch-border)'}`,
        borderRadius: 22, cursor: 'pointer', boxShadow: hover ? 'var(--punch-shadow-card-hover)' : 'var(--punch-shadow-card)',
        transition: 'all 0.18s var(--punch-ease)',
      }}
    >
      <div style={{ position: 'relative', width: '100%', height: 220, background: '#FFFFFF', borderBottom: '1px solid var(--punch-border-light)', padding: 10 }}>
        <img
          src={item.image}
          alt={item.title}
          loading="lazy"
          onError={() => setImgErr(true)}
          style={{ width: '100%', height: '100%', objectFit: 'contain', display: 'block', borderRadius: 10 }}
        />
      </div>
      <div style={{ padding: '16px 20px', flex: 1, display: 'flex', flexDirection: 'column', gap: 6, width: '100%' }}>
        <Tag variant="turquoise" icon={<Icon name={item.pillIcon} size={12} color="var(--punch-turquoise-text)" />}>{item.pill}</Tag>
        <div style={{ fontFamily: 'var(--punch-font-display)', fontSize: 16.5, fontWeight: 700, color: 'var(--punch-text)', marginTop: 4, lineHeight: 1.35 }}>
          {item.title}
        </div>
        <div style={{ fontFamily: 'var(--punch-font-body)', fontSize: 13.5, color: 'var(--punch-text-secondary)', lineHeight: 1.45 }}>
          {item.sub}
        </div>
        <div style={{
          marginTop: 'auto', paddingTop: 6,
          display: 'flex', alignItems: 'center', gap: 6,
          fontFamily: 'var(--punch-font-mono)', fontSize: 11.5, fontWeight: 600, color: 'var(--punch-turquoise-text)',
        }}>
          <Icon name="clock" size={13} color="var(--punch-turquoise-text)" />
          {item.dateLabel}{item.location ? ` · ${item.location}` : ''}
        </div>
      </div>
    </button>
  );
}

export function EventsPanel({ onBack, onAskPunch }) {
  const slides = React.useMemo(() => getCarouselSlides(new Date()), []);
  const eventItems = slides.filter((s) => s.kind === 'event');
  const newsItems = slides.filter((s) => s.kind === 'news');
  const [lightbox, setLightbox] = React.useState(null);
  const openPhotos = (photos, start) => setLightbox({ photos, start });
  const openPoster = (e) => openPhotos([{ src: e.image, label: e.title, note: `${e.sub} · ${e.dateLabel}` }], 0);

  return (
    <div style={{ width: 1080, height: 1920, position: 'relative', overflow: 'hidden' }}>
      <DetailPanel title="Events & News" subtitle="Brahma, Ashwamedha, workshops & campus news" icon="calendar" image={PANEL_PHOTOS.events} onBack={onBack} onAskPunch={onAskPunch}>
        <BrahmaCard onOpen={openPhotos} />
        <AshwamedhaCard onOpen={openPhotos} />

        <SectionLabel>EVENTS</SectionLabel>
        <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 16 }}>
          {eventItems.map((e) => (
            <EventPhotoCard key={e.id} item={e} onSelect={openPoster} />
          ))}
        </div>

        <SectionLabel>RECENT NEWS & ACHIEVEMENTS</SectionLabel>
        <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 16 }}>
          {newsItems.map((n) => (
            <EventPhotoCard key={n.id} item={n} onSelect={openPoster} />
          ))}
        </div>
      </DetailPanel>

      {lightbox && <PhotoLightbox {...lightbox} onClose={() => setLightbox(null)} />}
    </div>
  );
}
