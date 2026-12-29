import React from 'react';
import { Icon } from '../../components/core/Icon.jsx';
import { Tag } from '../../components/feedback/Tag.jsx';
import { getCarouselSlides } from '../../data/asietContent.js';
import { useClock } from '../../hooks/useClock.js';

const ROTATE_MS = 8000;

// Every slide gets the same picture area, running to the card's top, right and
// bottom edges, whatever shape its image is.
const FRAME_WIDTH = 430;
// Upright and square images stand this far in from the right edge; wide ones
// run right up to it.
const UPRIGHT_GAP = 28;

// Some event images are upright posters padded with white to a wide 900x400,
// which makes the poster tiny here. These copies have the padding cut off.
const TRIMMED = Object.fromEntries(
  ['ilead-2026', 'karate-2026', 'kirf-2025', 'patent-2026', 'sign2sound-2026', 'volleyball-2026']
    .map((n) => [`/assets/events/${n}.jpg`, `/assets/events/card/${n}.jpg`]),
);

// The whole image, never cropped or stretched, held against the right side.
// Its shape is only known once it has loaded, so it stays hidden until then.
function SlideImage({ src, alt }) {
  const [upright, setUpright] = React.useState(null);
  const gap = upright ? UPRIGHT_GAP : 0;
  return (
    <img
      src={src} alt={alt} draggable={false}
      onLoad={(e) => setUpright(e.currentTarget.naturalWidth <= e.currentTarget.naturalHeight)}
      style={{ position: 'absolute', top: 0, left: 0, width: `calc(100% - ${gap}px)`, height: '100%', objectFit: 'contain', objectPosition: 'right center', visibility: upright === null ? 'hidden' : 'visible' }}
    />
  );
}

function SlideArrow({ label, icon, onClick }) {
  return (
    <button type="button" onClick={onClick} aria-label={label} style={{
      width: 72, height: 72, flex: 'none', margin: '0 10px', borderRadius: '50%', cursor: 'pointer',
      display: 'inline-flex', alignItems: 'center', justifyContent: 'center',
      background: 'var(--punch-surface)', border: '1px solid var(--punch-border)', boxShadow: 'var(--punch-shadow-card)',
    }}>
      <Icon name={icon} size={30} color="var(--punch-turquoise-text)" />
    </button>
  );
}

export function Carousel({ onOpenPanel }) {
  // Recompute the slide list when the calendar day changes — the kiosk runs
  // for weeks, and events must drop off / appear without a reboot.
  const { now } = useClock();
  const dayKey = now.toDateString();
  const slides = React.useMemo(() => getCarouselSlides(new Date()), [dayKey]);

  const [idx, setIdx] = React.useState(0);
  const [paused, setPaused] = React.useState(false);
  const [press, setPress] = React.useState(false);
  const swipeRef = React.useRef(null);

  // If the slide list shrinks on a day change, keep idx in range.
  React.useEffect(() => {
    setIdx((i) => (i < slides.length ? i : 0));
  }, [slides.length]);

  React.useEffect(() => {
    if (paused || slides.length <= 1) return;
    const t = setInterval(() => setIdx((i) => (i + 1) % slides.length), ROTATE_MS);
    return () => clearInterval(t);
  }, [paused, slides.length]);

  const s = slides[idx];
  if (!s) return null;

  const handlePointerDown = (e) => {
    setPress(true);
    setPaused(true);
    swipeRef.current = { x: e.clientX, y: e.clientY, swiped: false };
  };

  const handlePointerMove = (e) => {
    const sw = swipeRef.current;
    if (!sw || sw.swiped || slides.length <= 1) return;
    const dx = e.clientX - sw.x;
    const dy = e.clientY - sw.y;
    if (Math.abs(dx) > 48 && Math.abs(dx) > Math.abs(dy) * 1.2) {
      sw.swiped = true;
      setPress(false);
      setIdx((i) => (dx < 0 ? (i + 1) % slides.length : (i - 1 + slides.length) % slides.length));
    }
  };

  const endPointer = () => {
    setPress(false);
    setPaused(false);
  };

  const handleCardClick = () => {
    if (swipeRef.current?.swiped) {
      swipeRef.current = null;
      return;
    }
    onOpenPanel('events');
  };

  return (
    <section style={{
      height: 536, flex: 'none', padding: '18px 56px 20px', position: 'relative', zIndex: 1,
      display: 'flex', alignItems: 'stretch',
    }}>
      <div style={{ flex: 1, minWidth: 0, display: 'flex', flexDirection: 'column', justifyContent: 'center' }}>
        <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: 14 }}>
          <div style={{ fontFamily: 'var(--punch-font-mono)', fontSize: 12, fontWeight: 700, letterSpacing: '2px', color: 'var(--punch-text-muted)' }}>WHAT'S HAPPENING AT ASIET</div>
        </div>
        <button
          onClick={handleCardClick}
          onMouseEnter={() => setPaused(true)}
          onMouseLeave={() => { setPaused(false); setPress(false); swipeRef.current = null; }}
          onPointerDown={handlePointerDown}
          onPointerMove={handlePointerMove}
          onPointerUp={endPointer}
          onPointerCancel={endPointer}
          style={{
            height: 376, width: '100%', background: 'var(--punch-surface)', borderRadius: 'var(--punch-radius-panel)', border: '1px solid var(--punch-border)',
            boxShadow: 'var(--punch-shadow-panel)', padding: '0 0 0 28px', overflow: 'hidden', display: 'flex', alignItems: 'center', gap: 24,
            cursor: 'pointer', textAlign: 'left', font: 'inherit', touchAction: 'pan-y',
            transform: press ? 'scale(0.99)' : 'scale(1)',
            transition: 'transform 0.15s var(--punch-ease)',
          }}
        >
          {/* key={idx} remounts on rotation; fadeInUp turns the hard cut into a soft transition */}
          <div style={{ flex: 1, minWidth: 0, animation: 'fadeInUp 0.45s var(--punch-ease) both' }} key={idx}>
            <Tag variant="turquoise" icon={<Icon name={s.pillIcon} size={14} color="var(--punch-turquoise-text)" anim="iconFloat" />}>{s.pill}</Tag>
            <h2 style={{ fontFamily: 'var(--punch-font-display)', fontSize: 30, fontWeight: 800, letterSpacing: '-0.5px', lineHeight: 1.18, color: 'var(--punch-text)', margin: '14px 0 8px' }}>{s.title}</h2>
            <div style={{ fontFamily: 'var(--punch-font-body)', fontSize: 17, fontWeight: 500, color: 'var(--punch-text-secondary)', marginBottom: 18 }}>{s.sub}</div>
            <span style={{ display: 'inline-flex', alignItems: 'center', gap: 8, padding: '8px 14px', background: 'var(--punch-fill-neutral)', border: '1px solid var(--punch-border)', borderRadius: 'var(--punch-radius-pill)', fontFamily: 'var(--punch-font-body)', fontSize: 13, fontWeight: 500, color: 'var(--punch-text-secondary)' }}>
              <Icon name="clock" size={14} color="var(--punch-text-muted)" />{s.dateLabel}
            </span>
            <div style={{ display: 'flex', alignItems: 'center', gap: 6, marginTop: 18, fontFamily: 'var(--punch-font-body)', fontSize: 15, fontWeight: 600, color: 'var(--punch-turquoise-text)' }}>
              Tap to learn more <Icon name="chevron-right" size={18} color="var(--punch-turquoise-text)" />
            </div>
          </div>
          <div style={{ width: FRAME_WIDTH, alignSelf: 'stretch', flex: 'none', position: 'relative', display: 'flex', alignItems: 'center', justifyContent: 'center' }}>
          {s.image ? (
            <SlideImage key={s.image} src={TRIMMED[s.image] || s.image} alt={s.title} />
          ) : (
            <div style={{ textAlign: 'center' }}>
              <div style={{ fontFamily: 'var(--punch-font-display)', fontSize: 80, fontWeight: 900, color: 'var(--punch-turquoise-tint)', lineHeight: 1 }}>{s.decor}</div>
                <div style={{ fontFamily: 'var(--punch-font-mono)', fontSize: 11, fontWeight: 700, letterSpacing: '1px', color: 'var(--punch-text-muted)', marginTop: 4 }}>{s.decorLabel}</div>
            </div>
          )}
        </div>
        </button>
        {/* Arrows for stepping through; dots (swipe works on the card too) */}
        <div style={{ display: 'flex', justifyContent: 'center', alignItems: 'center', marginTop: 10 }}>
          {slides.length > 1 && <SlideArrow label="Previous slide" icon="chevron-left" onClick={() => setIdx((idx - 1 + slides.length) % slides.length)} />}
          {slides.map((_, i) => (
            <button key={i} onClick={() => setIdx(i)} aria-label={`Slide ${i + 1}`} style={{
              width: 44, height: 68, display: 'inline-flex', alignItems: 'center', justifyContent: 'center',
              background: 'none', border: 'none', cursor: 'pointer', padding: 0,
            }}>
              <span style={{
                width: i === idx ? 24 : 8, height: 8, borderRadius: 999,
                background: i === idx ? 'var(--punch-turquoise)' : 'var(--punch-text-muted)',
                transition: 'all 0.3s ease',
              }} />
            </button>
          ))}
          {slides.length > 1 && <SlideArrow label="Next slide" icon="chevron-right" onClick={() => setIdx((idx + 1) % slides.length)} />}
        </div>
      </div>
    </section>
  );
}
