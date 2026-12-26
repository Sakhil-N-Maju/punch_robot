import React from 'react';
import { StatusDot } from '../../components/feedback/StatusDot.jsx';
import { useClock } from '../../hooks/useClock.js';

const PAD_X = 40;
const ACCREDITATIONS = ['AICTE Approved', 'NBA Accredited', "NAAC 'A' Grade"];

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
      <div style={{ display: 'flex', flexDirection: 'column', alignItems: 'center', gap: 4, width: 160, flex: 'none' }}>
        {/* The file is 900 x 900, so it stays sharp at this size. */}
        <img src="/assets/asiet-logo.jpg" width="144" height="144" alt="ASIET"
          style={{ objectFit: 'contain', borderRadius: 'var(--punch-radius-logo)' }} />
        <span style={{ fontFamily: 'var(--punch-font-mono)', fontSize: 12, color: 'var(--punch-text-muted)' }}>Est. 2001</span>
      </div>

      <div style={{ textAlign: 'center', flex: 1, padding: '0 16px' }}>
        {/* Same serif as the greeting on the home screen. */}
        <div style={{ fontFamily: 'var(--punch-font-serif)', fontSize: 27, fontWeight: 700, letterSpacing: '-0.3px', color: 'var(--punch-text)', lineHeight: 1.22 }}>
          Adi Shankara Institute of<br />Engineering and Technology
        </div>
        <div style={{ display: 'flex', justifyContent: 'center', gap: 8, marginTop: 11 }}>
          {ACCREDITATIONS.map((label) => (
            <span key={label} style={{
              fontFamily: 'var(--punch-font-body)', fontSize: 12, fontWeight: 700, lineHeight: 1,
              color: 'var(--punch-turquoise-text)', background: '#FFFFFF',
              border: '1px solid var(--punch-border)', borderRadius: 999, padding: '6px 12px',
              whiteSpace: 'nowrap',
            }}>
              {label}
            </span>
          ))}
        </div>
        <div style={{ fontFamily: 'var(--punch-font-body)', fontSize: 13, color: 'var(--punch-text-secondary)', marginTop: 9, lineHeight: 1.45 }}>
          Affiliated to APJ Abdul Kalam Technological University (KTU)
          <br />
          Kalady, Kerala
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
