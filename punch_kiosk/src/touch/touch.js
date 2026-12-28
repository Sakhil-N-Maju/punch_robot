import './touch.css';

/**
 * Touch behaviour shared by every screen, installed once from main.jsx:
 *   - a ripple where the finger lands, so a tap is visibly received
 *   - no "stuck hover": browsers fake a mouse-over after a tap, which left the
 *     last button looking pressed
 *   - no long-press menu, image drag or zoom
 *   - swipes: left/right between photos, down to close a photo, and from the
 *     left edge to go back
 *   - drag to scroll when the screen reports touches as a mouse (common on Linux)
 */

const SLOP = 12; // px a finger may wobble and still count as a tap

export function installTouch() {
  const block = (e) => e.preventDefault();
  window.addEventListener('contextmenu', block);
  window.addEventListener('dragstart', block);
  window.addEventListener('gesturestart', block);
  window.addEventListener('wheel', (e) => { if (e.ctrlKey) e.preventDefault(); }, { passive: false });

  installNoStickyHover();
  installRipple();
  installSwipes();
  installDragScroll();
}

function installNoStickyHover() {
  let touched = false;
  const note = (e) => { touched = e.pointerType !== 'mouse'; };
  window.addEventListener('pointerdown', note, true);
  window.addEventListener('pointermove', note, true);
  // React builds onMouseEnter/Leave from these two.
  const swallow = (e) => { if (touched) e.stopPropagation(); };
  window.addEventListener('mouseover', swallow, true);
  window.addEventListener('mouseout', swallow, true);
}

function installRipple() {
  const show = (button, x, y) => {
    if (!button.isConnected) return;
    const r = button.getBoundingClientRect();
    const style = getComputedStyle(button);
    const scale = r.width / (button.offsetWidth || r.width);
    const box = document.createElement('div');
    box.className = `punch-ripple${style.color === 'rgb(255, 255, 255)' ? ' light' : ''}`;
    Object.assign(box.style, {
      left: `${r.left}px`, top: `${r.top}px`, width: `${r.width}px`, height: `${r.height}px`,
      borderRadius: `${(parseFloat(style.borderTopLeftRadius) || 0) * scale}px`,
    });
    const size = 2 * Math.hypot(Math.max(x - r.left, r.right - x), Math.max(y - r.top, r.bottom - y));
    const dot = document.createElement('span');
    Object.assign(dot.style, {
      width: `${size}px`, height: `${size}px`,
      left: `${x - r.left - size / 2}px`, top: `${y - r.top - size / 2}px`,
    });
    box.appendChild(dot);
    document.body.appendChild(box);
    window.setTimeout(() => box.remove(), 520);
  };

  let pending = null;
  const cancel = () => { if (pending) { clearTimeout(pending.timer); pending = null; } };
  const fire = () => { if (pending) { const p = pending; cancel(); show(p.button, p.x, p.y); } };
  window.addEventListener('pointerdown', (e) => {
    cancel();
    const button = e.target.closest?.('button, [role="button"]');
    if (!button || button.disabled) return;
    // A short wait, so that starting to scroll over a card does not flash it.
    pending = { button, x: e.clientX, y: e.clientY, timer: window.setTimeout(fire, 70) };
  }, true);
  window.addEventListener('pointermove', (e) => {
    if (pending && Math.hypot(e.clientX - pending.x, e.clientY - pending.y) > SLOP) cancel();
  }, true);
  window.addEventListener('pointerup', fire, true);
  window.addEventListener('pointercancel', cancel, true);
}

/** Swallow the click a mouse sends at the end of a drag or swipe. */
function swallowNextClick() {
  const stop = (e) => { e.stopPropagation(); e.preventDefault(); };
  window.addEventListener('click', stop, { capture: true, once: true });
  window.setTimeout(() => window.removeEventListener('click', stop, { capture: true }), 80);
}

function installSwipes() {
  let start = null;

  const begin = (x, y, target) => { start = { x, y, dialog: target.closest?.('[role="dialog"]') }; };
  const end = (x, y, mouse) => {
    if (!start) return;
    const { x: x0, y: y0, dialog } = start;
    start = null;
    const frame = document.getElementById('punch-frame');
    if (!frame) return;
    const rect = frame.getBoundingClientRect();
    const k = rect.width / 1080;
    const dx = (x - x0) / k;
    const dy = (y - y0) / k;
    let button = null;
    if (dialog) {
      if (Math.abs(dx) > 80 && Math.abs(dx) > Math.abs(dy) * 1.3) {
        button = dialog.querySelector(`[aria-label="${dx < 0 ? 'Next' : 'Previous'} photo"]`);
      } else if (dy > 160 && dy > Math.abs(dx) * 1.3) {
        button = dialog.querySelector('[aria-label="Close photo"]');
      }
    } else if ((x0 - rect.left) / k < 48 && dx > 160 && dx > Math.abs(dy) * 2) {
      // The back button of the screen on top (the last one in the page).
      const backs = frame.querySelectorAll('.punch-layer header > button:first-child');
      button = backs[backs.length - 1];
    }
    if (button) {
      if (mouse) swallowNextClick();
      button.click();
    }
  };

  window.addEventListener('touchstart', (e) => {
    if (e.touches.length === 1) begin(e.touches[0].clientX, e.touches[0].clientY, e.target);
    else start = null;
  }, { passive: true, capture: true });
  window.addEventListener('touchend', (e) => end(e.changedTouches[0].clientX, e.changedTouches[0].clientY, false), { capture: true });
  window.addEventListener('pointerdown', (e) => { if (e.pointerType === 'mouse') begin(e.clientX, e.clientY, e.target); }, true);
  window.addEventListener('pointerup', (e) => { if (e.pointerType === 'mouse') end(e.clientX, e.clientY, true); }, true);
}

function scrollerOf(node) {
  for (let el = node; el && el !== document.body; el = el.parentElement) {
    if (el.scrollHeight > el.clientHeight + 4 && /auto|scroll/.test(getComputedStyle(el).overflowY)) return el;
  }
  return null;
}

function installDragScroll() {
  let drag = null;
  let glide = 0;

  window.addEventListener('pointerdown', (e) => {
    cancelAnimationFrame(glide);
    if (e.pointerType !== 'mouse' || e.button !== 0 || e.target.closest?.('input, textarea, [role="dialog"]')) return;
    const el = scrollerOf(e.target);
    if (!el) return;
    const k = el.getBoundingClientRect().height / (el.offsetHeight || 1);
    drag = { el, k, x: e.clientX, y: e.clientY, last: e.clientY, speed: 0, moved: false };
  }, true);

  window.addEventListener('pointermove', (e) => {
    if (!drag || e.pointerType !== 'mouse') return;
    if (!drag.moved) {
      const dy = Math.abs(e.clientY - drag.y);
      if (dy < SLOP || dy < Math.abs(e.clientX - drag.x)) return;
      drag.moved = true;
    }
    drag.speed = (drag.last - e.clientY) / drag.k;
    drag.el.scrollTop += drag.speed;
    drag.last = e.clientY;
  }, true);

  const release = () => {
    if (!drag) return;
    const { el, moved } = drag;
    let { speed } = drag;
    drag = null;
    if (!moved) return;
    swallowNextClick();
    const step = () => {
      speed *= 0.94;
      el.scrollTop += speed;
      if (Math.abs(speed) > 0.6) glide = requestAnimationFrame(step);
    };
    step();
  };
  window.addEventListener('pointerup', release, true);
  window.addEventListener('pointercancel', release, true);
}
