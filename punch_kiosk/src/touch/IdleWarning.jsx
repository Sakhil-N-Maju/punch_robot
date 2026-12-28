import React from 'react';

/**
 * IdleWarning — shown shortly before the kiosk returns to Home, so that someone
 * who is still reading does not lose their place without notice.
 */
export function IdleWarning({ seconds, onStay, onLeave }) {
  const button = {
    height: 96, borderRadius: 24, fontFamily: 'var(--punch-font-body)', fontSize: 26, fontWeight: 700, cursor: 'pointer',
  };
  return (
    <div
      data-idle-warning
      role="alertdialog"
      aria-label="Are you still there?"
      style={{
        position: 'absolute', inset: 0, zIndex: 40, display: 'flex', alignItems: 'center', justifyContent: 'center',
        background: 'rgba(10,10,10,0.55)', animation: 'fadeInUp 0.2s ease both',
      }}
    >
      <div style={{ width: 720, padding: '56px 48px 48px', borderRadius: 36, background: 'var(--punch-surface)', textAlign: 'center' }}>
        <div style={{ fontFamily: 'var(--punch-font-display)', fontSize: 40, fontWeight: 800, color: 'var(--punch-text)' }}>Are you still there?</div>
        <div style={{ fontFamily: 'var(--punch-font-body)', fontSize: 22, color: 'var(--punch-text-secondary)', margin: '14px 0 36px' }}>
          Going back to the home screen in <strong>{seconds}</strong> seconds.
        </div>
        <div style={{ display: 'flex', flexDirection: 'column', gap: 18 }}>
          <button type="button" onClick={onStay} style={{ ...button, border: 'none', background: 'var(--punch-gradient-deep)', color: '#FFFFFF' }}>
            Yes, keep going
          </button>
          <button type="button" onClick={onLeave} style={{ ...button, border: '2px solid var(--punch-border)', background: 'var(--punch-surface)', color: 'var(--punch-text-secondary)' }}>
            Start over
          </button>
        </div>
      </div>
    </div>
  );
}
