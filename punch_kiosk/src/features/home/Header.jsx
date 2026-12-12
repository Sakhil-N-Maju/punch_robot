import React from 'react';
import { StatusDot } from '../../components/feedback/StatusDot.jsx';
import { useClock } from '../../hooks/useClock.js';

const PAD_X = 56;

export function Header({ camera = null }) {
  const { time, date } = useClock();

  return (
    <header style={{
      height: 192, flex: 'none', display: 'flex', alignItems: 'center', justifyContent: 'space-between',
      padding: `0 ${PAD_X}px`,
      background: 'var(--punch-glass-bg)',
      backdropFilter: 'blur(12px)', WebkitBackdropFilter: 'blur(12px)',
      borderBottom: '1px solid var(--punch-border)',
      boxShadow: 'var(--punch-shadow-header)',
      position: 'relative', zIndex: 2,
    }}>
      <div style={{ display: 'flex', flexDirection: 'column', alignItems: 'center', gap: 8, width: 200 }}>
        <img src="/assets/asiet-logo.jpg" width="68" height="68" alt="ASIET"
          style={{ objectFit: 'contain', borderRadius: 'var(--punch-radius-logo)' }} />
        <span style={{ fontFamily: 'var(--punch-font-mono)', fontSize: 11, color: 'var(--punch-text-muted)' }}>Est. 2001</span>
      </div>

      <div style={{ textAlign: 'center', flex: 1, maxWidth: 560 }}>
        <div style={{ fontFamily: 'var(--punch-font-display)', fontSize: 17, fontWeight: 800, letterSpacing: '0.6px', color: 'var(--punch-text)', lineHeight: 1.25 }}>
          ADI SHANKARA INSTITUTE OF ENGINEERING AND TECHNOLOGY
        </div>
        <div style={{ width: 200, height: 1, background: 'var(--punch-border)', margin: '8px auto' }} />
        <div style={{ fontFamily: 'var(--punch-font-body)', fontSize: 12, color: 'var(--punch-text-muted)' }}>
          Approved by AICTE · Affiliated to APJ Abdul Kalam Technological University (KTU)
        </div>
        <div style={{ fontFamily: 'var(--punch-font-body)', fontSize: 11, color: 'var(--punch-text-muted)', marginTop: 4 }}>
          NBA Accredited · NAAC 'A' Grade · Kalady, Kerala
        </div>
      </div>

      <div style={{ width: 200, textAlign: 'right', display: 'flex', flexDirection: 'column', alignItems: 'flex-end', gap: 4 }}>
        <span style={{ fontFamily: 'var(--punch-font-mono)', fontSize: 40, fontWeight: 700, color: 'var(--punch-text)', lineHeight: 1 }}>{time}</span>
        <span style={{ fontFamily: 'var(--punch-font-body)', fontSize: 15, fontWeight: 500, color: 'var(--punch-text-secondary)' }}>{date}</span>
        <StatusDot label="Online" style={{ marginTop: 2 }} />
        {camera?.connected && (
          // Kiosk/greetingd is up -- Emotion/README.md: "The analyzing flag
          // in the payload exists so the kiosk UI can show a camera-active
          // indicator too." Only rendered once the bridge actually confirms
          // itself (useFaceGreeting's hello handshake) -- no indicator at
          // all is more honest than one that's always on regardless of
          // whether anything is really watching.
          <StatusDot
            label={camera.analyzing ? 'Camera' : 'Camera idle'}
            active={camera.analyzing}
            style={{ marginTop: 2 }}
          />
        )}
      </div>
    </header>
  );
}
