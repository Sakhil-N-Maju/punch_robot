import React, { useEffect, useRef, useState } from 'react';
import { BUBBLE_H, BUBBLE_W, BUBBLES, PunchBubble, textArea } from './PunchBubble.jsx';

const CHANGE_MS = 10000;

// Pictures of Punch, one per face. Each already includes what the hand is doing:
//   hello - waving            happy - hand holding the screen edge, by the head
//   think - hand on the chin  wink  - hand holding the screen edge, by the head
// They were cut from the Punch animation video, with the kiosk home screen on
// the chest and the right side of the picture as the edge of the screen.
const POSES = ['hello', 'happy', 'wink', 'think'];
const POSE_W = 266;          // 72% of the 370x420 pictures
const POSE_H = 302;

// One entry is shown every 10 seconds: a face, a line that suits it, and the
// comic bubble (from PunchBubble.jsx) the line is shown in.
const MOODS = [
  { bubble: 'oval',    pose: 'hello', label: 'WELCOME',       cloud: 'Welcome to ASIET! Tap me to chat.' },
  { bubble: 'round',   pose: 'happy', label: 'HERE TO HELP',  cloud: 'Ask me about courses, admissions or events.' },
  { bubble: 'box',     pose: 'wink',  label: 'QUICK TIP',     cloud: 'Lost? I can show you the way on the map.' },
  { bubble: 'thought', pose: 'think', label: 'HAVE A DOUBT?', cloud: 'Which department suits you? Let’s find out.' },
  { bubble: 'scallop', pose: 'hello', label: 'CAMPUS LIFE',   cloud: 'Clubs, hostels, library… ask me anything!' },
  { bubble: 'burst',   pose: 'wink',  label: 'PSST!',         cloud: 'Don’t be shy. Tap and say hi!' },
];

// Positions on the 1080x1920 home screen, measured from its top right corner:
// Punch sits between the header and the Quick Access cards.
const EDGE = -8;        // the pictures reach 8px past the screen, hiding their cut side when Punch leans out
const POSE_TOP = 340;
const CLOUD_TOP = 200;
// The body fades out above the cards.
const FADE = 'linear-gradient(to bottom, #000 66%, transparent 86%)';

const reducedMotion = () => window.matchMedia?.('(prefers-reduced-motion: reduce)').matches;

/**
 * PunchMascot — Punch peeking in from the right edge of the screen. Face, hand
 * and speech cloud change every 10 seconds.
 * The parent must be the full home frame, which clips Punch at its right side.
 */
export function PunchMascot({ onClick }) {
  const leanRef = useRef(null);
  const [idx, setIdx] = useState(0);
  const [pressed, setPressed] = useState(false);
  const [still] = useState(reducedMotion);
  const mood = MOODS[idx];

  useEffect(() => {
    const t = setInterval(() => setIdx((i) => (i + 1) % MOODS.length), CHANGE_MS);
    return () => clearInterval(t);
  }, []);

  // New mood: lean out a little. The robot only moves leftwards from the edge
  // for a moment, so the picture's cut side is never far from it.
  useEffect(() => {
    if (still) return;
    leanRef.current?.animate?.(
      [{ transform: 'translateX(0)' }, { transform: 'translateX(-8px)', offset: 0.4 }, { transform: 'translateX(0)' }],
      { duration: 800, easing: 'ease-in-out' },
    );
  }, [idx, still]);

  const press = {
    onPointerDown: () => setPressed(true),
    onPointerUp: () => setPressed(false),
    onPointerLeave: () => setPressed(false),
    onPointerCancel: () => setPressed(false),
  };

  return (
    <div style={{ position: 'absolute', top: 0, right: 0, width: 0, height: 0, zIndex: 6 }}>
      {/* The robot. Only the buttons take taps, so the picture never steals
          them from the carousel. */}
      <div style={{ pointerEvents: 'none', animation: 'punchPeekIn 0.9s var(--punch-ease) both' }}>
        <div ref={leanRef}>
          <div
            style={{
              position: 'absolute', right: EDGE, top: POSE_TOP, width: POSE_W, height: POSE_H,
              transformOrigin: '100% 50%',
              transform: `scale(${pressed ? 0.97 : 1})`,
              transition: 'transform 0.16s var(--punch-ease)',
              maskImage: FADE, WebkitMaskImage: FADE,
            }}
          >
            {POSES.map((pose) => (
              <img
                key={pose}
                src={`/assets/mascot/${pose}.${still ? 'png' : 'webp'}`}
                alt=""
                draggable={false}
                style={{
                  position: 'absolute', inset: 0, width: '100%', height: '100%',
                  opacity: pose === mood.pose ? 1 : 0,
                  visibility: pose === mood.pose ? 'visible' : 'hidden',
                  transition: 'opacity 0.3s ease, visibility 0.3s',
                }}
              />
            ))}
          </div>
        </div>
      </div>

      <button
        type="button"
        onClick={onClick}
        {...press}
        aria-label="Ask Punch — tap to chat"
        data-punch-expression={mood.pose}
        style={{
          position: 'absolute', right: 0, width: 230, top: POSE_TOP + 13, height: 205,
          background: 'transparent', border: 'none', padding: 0, cursor: 'pointer',
        }}
      />

      <button
        type="button"
        onClick={onClick}
        aria-label={`Punch says: ${mood.cloud} Tap to chat`}
        style={{
          position: 'absolute', top: CLOUD_TOP, right: 8, width: BUBBLE_W, height: BUBBLE_H,
          background: 'transparent', border: 'none', padding: 0, cursor: 'pointer',
          textAlign: 'center', overflow: 'visible',
        }}
      >
        {/* key restarts the pop-in each time the message changes */}
        <div key={idx} style={{ position: 'relative', width: '100%', height: '100%', animation: 'punchCloudPop 0.36s var(--punch-ease) both' }}>
          <PunchBubble kind={mood.bubble} />
          {/* Each shape says where its words fit. */}
          <div
            data-bubble-text=""
            style={{
              position: 'absolute', ...textArea(BUBBLES[mood.bubble].text),
              display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center',
              pointerEvents: 'none',
            }}
          >
            <div style={{ fontFamily: 'var(--punch-font-mono)', fontSize: 9, fontWeight: 800, letterSpacing: '1.2px', color: 'var(--punch-turquoise-text)', marginBottom: 3 }}>
              {mood.label}
            </div>
            <div style={{ fontFamily: 'var(--punch-font-display)', fontSize: 14, fontWeight: 700, lineHeight: 1.22, color: 'var(--punch-text)' }}>
              {mood.cloud}
            </div>
          </div>
        </div>
      </button>

      <span
        style={{
          position: 'absolute', top: POSE_TOP + 220, right: 16, pointerEvents: 'none',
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
