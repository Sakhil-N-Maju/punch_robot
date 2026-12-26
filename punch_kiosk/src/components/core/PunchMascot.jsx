import React, { useEffect, useRef, useState } from 'react';
import { PunchCloudBackdrop, PunchRobotStageSvg } from './PunchArtwork.jsx';

const CHANGE_MS = 10000;

// One entry is shown every 10 seconds: a face, and a line that suits it.
// `name` is one of the four faces in PunchArtwork.jsx.
const MOODS = [
  { name: 'Happy', label: 'WELCOME',        cloud: 'Welcome to ASIET! Tap me to chat.' },
  { name: 'Round', label: 'HERE TO HELP',   cloud: 'Ask me about courses, admissions or events.' },
  { name: 'Wink',  label: 'QUICK TIP',      cloud: 'Lost? I can show you the way on the map.' },
  { name: 'Think', label: 'HAVE A DOUBT?',  cloud: 'Which department suits you? Let’s find out.' },
  { name: 'Happy', label: 'CAMPUS LIFE',    cloud: 'Clubs, hostels, library… ask me anything!' },
  { name: 'Wink',  label: 'PSST!',          cloud: 'Don’t be shy. Tap and say hi!' },
];

// Pixels per artwork unit, and where the face sits in the rendered SVG
// (the SVG's viewBox is "270 436 420 644", the face is at 524,529).
const SCALE = 0.8;
const FACE_X = (524 - 270) * SCALE;
const FACE_Y = (529 - 436) * SCALE;

// Where the face lands inside the Carousel's narrow mascot column.
const PEEK_X = 108;
const PEEK_Y = 222;
const BODY_TILT = -47; // leans in from the right; the body runs off the screen
const HEAD_TILT = 20;  // straightens the head a little against that lean

function poseArm(host, px, py, shoulder, elbow, wrist, spread, upperLength) {
  if (!host) return;
  host.setAttribute('transform', `translate(${px} ${py}) rotate(${shoulder})`);
  host.querySelector('.up')?.setAttribute('transform', `scale(1 ${upperLength})`);
  host.querySelector('.fore')?.setAttribute('transform', `translate(0 ${95 * upperLength}) rotate(${elbow})`);
  host.querySelector('.hand')?.setAttribute('transform', `translate(0 96) rotate(${wrist}) scale(1.45)`);
  host.querySelectorAll('.f').forEach((f, i) => {
    const base = f.getAttribute('transform')?.match(/translate\(([^)]+)\)/)?.[1];
    if (base) f.setAttribute('transform', `translate(${base}) rotate(${(i - 1.5) * spread * 9})`);
  });
  host.querySelector('.thumb')?.setAttribute('transform', `translate(11 8) rotate(${spread * 18})`);
}

/**
 * PunchMascot — Punch peeking in from the right edge of the screen: head, one
 * shoulder and a waving hand. Face and speech cloud change every 10 seconds.
 * The parent must sit against the right side of the frame, which clips the rest.
 */
export function PunchMascot({ onClick }) {
  const refs = useRef({});
  const leanRef = useRef(null);
  const [idx, setIdx] = useState(0);
  const [pressed, setPressed] = useState(false);
  const mood = MOODS[idx];

  useEffect(() => {
    const t = setInterval(() => setIdx((i) => (i + 1) % MOODS.length), CHANGE_MS);
    return () => clearInterval(t);
  }, []);

  // Pose the rig once.
  useEffect(() => {
    const { head, face, ringEyes, armL, armR } = refs.current;
    head?.setAttribute('transform', `rotate(${HEAD_TILT} 528 606)`);
    face?.setAttribute('transform', 'translate(518 529)'); // glancing at the visitor
    if (ringEyes) {
      Object.assign(ringEyes.style, {
        transformBox: 'fill-box', transformOrigin: 'center', animation: 'punchBlink 4.5s infinite',
      });
    }
    poseArm(armL, 421, 655, 48, 118, 8, 1, 0.85);
    poseArm(armR, 637, 661, -11, 13, -2, 0.15, 1);
  }, []);

  // New mood: cross-fade the face, lean out a little and wave.
  useEffect(() => {
    ['Round', 'Happy', 'Wink', 'Think'].forEach((name) => {
      const node = refs.current[name];
      if (!node) return;
      node.style.transition = 'opacity 0.3s ease';
      node.style.opacity = name === mood.name ? 1 : 0;
    });
    if (window.matchMedia?.('(prefers-reduced-motion: reduce)').matches) return;
    leanRef.current?.animate?.(
      [{ transform: 'translateX(0)' }, { transform: 'translateX(-18px)', offset: 0.4 }, { transform: 'translateX(0)' }],
      { duration: 800, easing: 'ease-in-out' },
    );
    refs.current.armL?.querySelector('.hand > g')?.animate?.(
      [{ transform: 'rotate(0deg)' }, { transform: 'rotate(-18deg)' }, { transform: 'rotate(14deg)' }, { transform: 'rotate(0deg)' }],
      { duration: 650, iterations: 2, delay: 200 },
    );
  }, [idx, mood.name]);

  const press = {
    onPointerDown: () => setPressed(true),
    onPointerUp: () => setPressed(false),
    onPointerLeave: () => setPressed(false),
    onPointerCancel: () => setPressed(false),
  };

  return (
    <div style={{ position: 'absolute', inset: 0, zIndex: 40 }}>
      {/* The robot. Only the button below takes taps, so the large rotated
          drawing never steals them from the carousel. */}
      <div style={{ pointerEvents: 'none', animation: 'punchPeekIn 0.9s var(--punch-ease) both' }}>
        <div ref={leanRef}>
          <div style={{ animation: 'punchFloat 4s ease-in-out infinite' }}>
            <div
              style={{
                position: 'absolute',
                left: PEEK_X - FACE_X,
                top: PEEK_Y - FACE_Y,
                width: 420 * SCALE,
                height: 644 * SCALE,
                transformOrigin: `${FACE_X}px ${FACE_Y}px`,
                transform: `rotate(${BODY_TILT}deg) scale(${pressed ? 0.97 : 1})`,
                transition: 'transform 0.16s var(--punch-ease)',
              }}
            >
              <PunchRobotStageSvg ref={refs} />
            </div>
          </div>
        </div>
      </div>

      <button
        type="button"
        onClick={onClick}
        {...press}
        aria-label="Ask Punch — tap to chat"
        data-punch-expression={mood.name}
        style={{
          position: 'absolute', left: 0, right: -40, top: PEEK_Y - 80, height: 270,
          background: 'transparent', border: 'none', padding: 0, cursor: 'pointer',
        }}
      />

      <button
        type="button"
        onClick={onClick}
        aria-label={`Punch says: ${mood.cloud} Tap to chat`}
        style={{
          position: 'absolute', top: PEEK_Y - 270, right: 34, width: 288, height: 196,
          background: 'transparent', border: 'none', padding: 0, cursor: 'pointer',
          textAlign: 'center', overflow: 'visible',
        }}
      >
        {/* key restarts the pop-in each time the message changes */}
        <div key={idx} style={{ position: 'relative', width: '100%', height: '100%', animation: 'punchCloudPop 0.36s var(--punch-ease) both' }}>
          <PunchCloudBackdrop />
          <div
            style={{
              position: 'absolute', left: '12%', right: '13%', top: '20%', bottom: '26%',
              display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center',
              pointerEvents: 'none',
            }}
          >
            <div style={{ fontFamily: 'var(--punch-font-mono)', fontSize: 11, fontWeight: 800, letterSpacing: '1.4px', color: 'var(--punch-turquoise-text)', marginBottom: 6 }}>
              {mood.label}
            </div>
            <div style={{ fontFamily: 'var(--punch-font-display)', fontSize: 17, fontWeight: 700, lineHeight: 1.3, color: 'var(--punch-text)' }}>
              {mood.cloud}
            </div>
          </div>
        </div>
      </button>

      <span
        style={{
          position: 'absolute', top: PEEK_Y + 226, right: -24, pointerEvents: 'none',
          padding: '6px 14px', borderRadius: 999, whiteSpace: 'nowrap',
          background: 'var(--punch-turquoise-soft)', border: '1px solid rgba(20, 184, 166, 0.28)',
          fontFamily: 'var(--punch-font-mono)', fontSize: 11, fontWeight: 700, letterSpacing: '1.2px',
          color: 'var(--punch-turquoise-text)', textTransform: 'uppercase',
        }}
      >
        Tap to Ask Punch
      </span>
    </div>
  );
}
