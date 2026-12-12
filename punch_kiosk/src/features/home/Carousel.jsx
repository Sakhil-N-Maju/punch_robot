import React from 'react';
import { Icon } from '../../components/core/Icon.jsx';
import { Tag } from '../../components/feedback/Tag.jsx';
import { getCarouselSlides } from '../../data/asietContent.js';
import { useClock } from '../../hooks/useClock.js';

const ROTATE_MS = 8000;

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
    <section style={{ height: 536, flex: 'none', padding: '24px 56px 40px', position: 'relative', zIndex: 1 }}>
      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: 16 }}>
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
          height: 360, width: '100%', background: 'var(--punch-surface)', borderRadius: 'var(--punch-radius-panel)', border: '1px solid var(--punch-border)',
          boxShadow: 'var(--punch-shadow-panel)', padding: '48px 52px', display: 'flex', alignItems: 'center', gap: 40,
          cursor: 'pointer', textAlign: 'left', font: 'inherit', touchAction: 'pan-y',
          transform: press ? 'scale(0.99)' : 'scale(1)',
          transition: 'transform 0.15s var(--punch-ease)',
        }}
      >
        {/* key={idx} remounts on rotation; fadeInUp turns the hard cut into a soft transition */}
        <div style={{ flex: 1, minWidth: 0, animation: 'fadeInUp 0.45s var(--punch-ease) both' }} key={idx}>
          <Tag variant="turquoise" icon={<Icon name={s.pillIcon} size={14} color="var(--punch-turquoise-text)" anim="iconFloat" />}>{s.pill}</Tag>
          <h2 style={{ fontFamily: 'var(--punch-font-display)', fontSize: 36, fontWeight: 800, letterSpacing: '-0.5px', color: 'var(--punch-text)', margin: '18px 0 10px' }}>{s.title}</h2>
          <div style={{ fontFamily: 'var(--punch-font-body)', fontSize: 19, fontWeight: 500, color: 'var(--punch-text-secondary)', marginBottom: 22 }}>{s.sub}</div>
          <span style={{ display: 'inline-flex', alignItems: 'center', gap: 8, padding: '10px 16px', background: 'var(--punch-fill-neutral)', border: '1px solid var(--punch-border)', borderRadius: 'var(--punch-radius-pill)', fontFamily: 'var(--punch-font-body)', fontSize: 14, fontWeight: 500, color: 'var(--punch-text-secondary)' }}>
            <Icon name="clock" size={15} color="var(--punch-text-muted)" />{s.dateLabel}
          </span>
          <div style={{ display: 'flex', alignItems: 'center', gap: 6, marginTop: 24, fontFamily: 'var(--punch-font-body)', fontSize: 15, fontWeight: 600, color: 'var(--punch-turquoise-text)' }}>
            Tap to learn more <Icon name="chevron-right" size={18} color="var(--punch-turquoise-text)" />
          </div>
        </div>
        <div style={{ width: 180, flex: 'none', textAlign: 'center' }}>
          <div style={{ fontFamily: 'var(--punch-font-display)', fontSize: 96, fontWeight: 900, color: 'var(--punch-turquoise-tint)', lineHeight: 1 }}>{s.decor}</div>
          <div style={{ fontFamily: 'var(--punch-font-mono)', fontSize: 12, fontWeight: 700, letterSpacing: '1px', color: 'var(--punch-text-muted)', marginTop: 4 }}>{s.decorLabel}</div>
        </div>
      </button>
      {/* Dots: 44x44 hit areas (WCAG target size) around small visual dots */}
      <div style={{ display: 'flex', justifyContent: 'center', marginTop: 6 }}>
        {slides.map((_, i) => (
          <button key={i} onClick={() => setIdx(i)} aria-label={`Slide ${i + 1}`} style={{
            width: 44, height: 44, display: 'inline-flex', alignItems: 'center', justifyContent: 'center',
            background: 'none', border: 'none', cursor: 'pointer', padding: 0,
          }}>
            <span style={{
              width: i === idx ? 24 : 8, height: 8, borderRadius: 999,
              background: i === idx ? 'var(--punch-turquoise)' : 'var(--punch-text-muted)',
              transition: 'all 0.3s ease',
            }} />
          </button>
        ))}
      </div>
    </section>
  );
}
