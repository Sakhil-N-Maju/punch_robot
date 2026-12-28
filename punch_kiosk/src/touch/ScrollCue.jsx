import React from 'react';
import { Icon } from '../components/core/Icon.jsx';

/**
 * ScrollCue — scrollbars are hidden, so say when there is more to see. Watches
 * whatever scrolls in the middle of the screen (a panel, the chat, or the page
 * inside the campus map) and offers "More below" and "Top" buttons.
 */
function findScroller(frame) {
  const r = frame.getBoundingClientRect();
  let el = document.elementFromPoint(r.left + r.width / 2, r.top + r.height * 0.55);
  if (el?.tagName === 'IFRAME') {
    const page = el.contentDocument?.querySelector('.page');
    return page ? { el: page, host: el } : null;
  }
  for (; el && el !== frame; el = el.parentElement) {
    if (el.scrollHeight > el.clientHeight + 40 && /auto|scroll/.test(getComputedStyle(el).overflowY)) return { el };
  }
  return null;
}

function measure(frame) {
  // While typing, the keyboard has the bottom of the screen.
  if (frame.querySelector('[aria-label="Hide keyboard"]')) return null;
  const found = findScroller(frame);
  if (!found) return null;
  const { el, host } = found;
  const f = frame.getBoundingClientRect();
  const k = f.width / 1080;
  const box = (host || el).getBoundingClientRect();
  const below = el.scrollHeight - el.clientHeight - el.scrollTop;
  return {
    el,
    bottom: Math.round((f.bottom - box.bottom) / k),
    more: el.scrollTop < 40 && below > 120,
    top: el.scrollTop > 700,
  };
}

const pill = {
  position: 'absolute', zIndex: 15, display: 'inline-flex', alignItems: 'center', gap: 10, height: 68,
  padding: '0 28px', borderRadius: 999, border: '1px solid var(--punch-turquoise-ring)',
  background: 'rgba(255,255,255,0.96)', color: 'var(--punch-turquoise-text)', cursor: 'pointer',
  fontFamily: 'var(--punch-font-body)', fontSize: 19, fontWeight: 600,
  boxShadow: '0 8px 24px rgba(13,116,108,0.22)', animation: 'fadeInUp 0.25s ease both',
};

// compact: an arrow at the edge, so the pill does not sit on a chat reply.
export function ScrollCue({ frameRef, compact = false }) {
  const [state, setState] = React.useState(null);

  React.useEffect(() => {
    const update = () => {
      const next = frameRef.current ? measure(frameRef.current) : null;
      setState((old) => (
        old?.el === next?.el && old?.more === next?.more && old?.top === next?.top && old?.bottom === next?.bottom ? old : next
      ));
    };
    const t = window.setInterval(update, 350);
    window.addEventListener('scroll', update, true);
    return () => { window.clearInterval(t); window.removeEventListener('scroll', update, true); };
  }, [frameRef]);

  if (!state) return null;
  const { el, bottom, more, top } = state;

  return (
    <>
      {more && (
        <button
          type="button"
          onClick={() => el.scrollBy({ top: el.clientHeight * 0.7, behavior: 'smooth' })}
          aria-label="More below"
          style={compact
            ? { ...pill, right: 24, width: 68, padding: 0, justifyContent: 'center', bottom: bottom + 24 }
            : { ...pill, left: '50%', marginLeft: -110, width: 220, justifyContent: 'center', bottom: bottom + 24 }}
        >
          {!compact && 'More below'}
          <Icon name="chevron-down" size={20} color="var(--punch-turquoise-text)" />
        </button>
      )}
      {top && (
        <button
          type="button"
          onClick={() => el.scrollTo({ top: 0, behavior: 'smooth' })}
          style={{ ...pill, right: 32, bottom: bottom + 24 }}
        >
          <Icon name="arrow-big-up" size={20} color="var(--punch-turquoise-text)" />
          Top
        </button>
      )}
    </>
  );
}
