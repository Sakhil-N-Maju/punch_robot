import React, { useEffect, useRef, useState } from 'react';
import {
  PUNCH_BLINKS,
  PUNCH_DURATION,
  PUNCH_EXPR_TIMELINE,
  PUNCH_LOOP_START,
  PUNCH_TRACKS as T,
  PUNCH_WAVE_WINDOW as WAVE,
  PUNCH_XFADE as XFADE,
  PunchCloudBackdrop,
  PunchRobotStageSvg,
  clamp,
  getActiveExprSegment,
} from './PunchArtwork.jsx';

const PAUSE_ON_THINK_SEC = 0.9;
const LOOP_SPAN = PUNCH_DURATION - PUNCH_LOOP_START + PAUSE_ON_THINK_SEC;

function setArm(host, px, py, sh, el, wr, open, ul, fl, hs) {
  if (!host) return;
  host.setAttribute('transform', `translate(${px} ${py}) rotate(${sh})`);
  const up = host.querySelector('.up');
  const fore = host.querySelector('.fore');
  const foreShape = host.querySelector('.foreShape');
  const hand = host.querySelector('.hand');
  if (up) up.setAttribute('transform', `scale(1 ${ul})`);
  if (fore) fore.setAttribute('transform', `translate(0 ${95 * ul}) rotate(${el})`);
  if (foreShape) foreShape.setAttribute('transform', `scale(1 ${fl})`);
  if (hand) hand.setAttribute('transform', `translate(0 ${96 * fl}) rotate(${wr}) scale(${hs * 1.45})`);
  host.querySelectorAll('.f').forEach((f, i) => {
    const m = f.getAttribute('transform')?.match(/translate\(([^)]+)\)/);
    if (!m) return;
    const base = m[1];
    const ang = (i - 1.5) * open * 9 + (1 - open) * (i - 1.5) * -2;
    const curl = 0.78 + 0.22 * open;
    f.setAttribute('transform', `translate(${base}) rotate(${ang}) scale(1 ${curl})`);
  });
  const th = host.querySelector('.thumb');
  if (th) th.setAttribute('transform', `translate(11 8) rotate(${open * 18})`);
}

/**
 * PunchMascot — interactive standing SVG companion driven by the user's HTML
 * Hermite spline rig, paired with an elevated sculpted `#cloudShapes` bubble whose
 * writing changes in sync with Punch's active facial expression.
 */
export function PunchMascot({ onClick, width = 286, height = 438, style = {} }) {
  const refs = useRef({});
  const [segIdx, setSegIdx] = useState(1); // Start ready in Happy wave pose
  const segIdxRef = useRef(1);
  const [pressed, setPressed] = useState(false);

  const reducedMotion =
    typeof window !== 'undefined' &&
    window.matchMedia?.('(prefers-reduced-motion: reduce)').matches;

  useEffect(() => {
    const applyFrame = (t) => {
      const clampedT = clamp(t, 0, PUNCH_DURATION);
      const breathe = Math.sin(clampedT * 2.1) * 1.3;
      const { robot, head, face, ringEyes, Round, Happy, Wink, Think, armL, armR, band } = refs.current;
      if (!robot || !head || !face) return;

      robot.setAttribute(
        'transform',
        `translate(${T.bx(clampedT).toFixed(2)} ${(breathe * 0.4).toFixed(2)}) rotate(${(T.lean(clampedT) + Math.sin(clampedT * 1.3) * 0.35).toFixed(2)} 528 1060)`
      );
      head.setAttribute(
        'transform',
        `translate(${T.hdx(clampedT).toFixed(2)} ${(T.hdy(clampedT) + breathe * 0.6).toFixed(2)}) rotate(${T.hr(clampedT).toFixed(2)} 528 606)`
      );

      const gaze = clampedT < 2.3 ? -4 : clampedT > 8.2 ? 4 : 0;
      face.setAttribute('transform', `translate(${524 + gaze} 529)`);

      const cur = getActiveExprSegment(clampedT);
      if (cur !== segIdxRef.current) {
        segIdxRef.current = cur;
        setSegIdx(cur);
      }

      const exNodes = { Round, Happy, Wink, Think };
      Object.values(exNodes).forEach((node) => {
        if (node) node.style.opacity = 0;
      });
      const seg = PUNCH_EXPR_TIMELINE[cur];
      const w = clamp((clampedT - seg.t) / XFADE);
      if (cur === 0) {
        if (exNodes[seg.name]) exNodes[seg.name].style.opacity = 1;
      } else {
        const prevSeg = PUNCH_EXPR_TIMELINE[cur - 1];
        if (exNodes[seg.name]) exNodes[seg.name].style.opacity = w;
        if (prevSeg.name !== seg.name && exNodes[prevSeg.name]) {
          exNodes[prevSeg.name].style.opacity = 1 - w;
        } else if (prevSeg.name === seg.name && exNodes[seg.name]) {
          exNodes[seg.name].style.opacity = 1;
        }
      }

      if (ringEyes) {
        let blink = 1;
        PUNCH_BLINKS.forEach((b) => {
          const d = Math.abs(clampedT - (b + 0.06));
          if (d < 0.06) blink = Math.min(blink, 0.12 + 0.88 * (d / 0.06));
        });
        ringEyes.setAttribute('transform', `translate(0 ${(1 - blink) * -2}) scale(1 ${blink})`);
      }

      let wob = 0;
      let ewob = 0;
      if (clampedT > WAVE[0] && clampedT < WAVE[1] + 0.1) {
        const a = clamp((clampedT - WAVE[0]) / 0.25) * clamp((WAVE[1] + 0.1 - clampedT) / 0.25);
        wob = Math.sin((clampedT - WAVE[0]) * 2 * Math.PI * 2.3) * 20 * a;
        ewob = Math.sin((clampedT - WAVE[0]) * 2 * Math.PI * 2.3 + 1) * 5 * a;
      }

      setArm(armL, 421, 655, T.lsh(clampedT), T.lel(clampedT) + ewob, T.lwr(clampedT) + wob, clamp(T.lop(clampedT)), T.lul(clampedT), T.lfl(clampedT), T.lhs(clampedT));
      setArm(armR, 637, 661, T.rsh(clampedT) + Math.sin(clampedT * 1.3 + 1) * 0.6, T.rel(clampedT), -2, 0.15, 1, 1, 1);

      if (band) {
        band.style.opacity = (0.82 + 0.18 * Math.sin(clampedT * 3)).toFixed(3);
      }
    };

    if (reducedMotion) {
      applyFrame(3.6);
      return undefined;
    }

    let rafId = 0;
    const t0 = performance.now();
    const step = (now) => {
      const elapsed = (now - t0) / 1000;
      // Smooth entry from 1.6s -> 2.0s once, then loop seamlessly between 2.0s and 10.04s (+ dwell)
      let t;
      if (elapsed < 0.4) {
        t = 1.6 + elapsed;
      } else {
        const loopPos = (elapsed - 0.4) % LOOP_SPAN;
        t = Math.min(PUNCH_DURATION, PUNCH_LOOP_START + loopPos);
      }
      applyFrame(t);
      rafId = requestAnimationFrame(step);
    };
    rafId = requestAnimationFrame(step);
    return () => cancelAnimationFrame(rafId);
  }, [reducedMotion]);

  const activeSeg = PUNCH_EXPR_TIMELINE[segIdx] || PUNCH_EXPR_TIMELINE[1];

  return (
    <div
      style={{
        position: 'relative',
        width,
        display: 'flex',
        flexDirection: 'column',
        alignItems: 'center',
        justifyContent: 'flex-end',
        overflow: 'visible',
        zIndex: 40,
        ...style,
      }}
    >
      {/* Elevated `#cloudShapes` speech cloud floating ABOVE adjacent elements */}
      <button
        type="button"
        onClick={onClick}
        aria-label={`Punch says: ${activeSeg.cloud}. Tap to chat`}
        data-punch-expression={activeSeg.name}
        style={{
          position: 'absolute',
          top: -76,
          right: 112,
          width: 288,
          height: 196,
          zIndex: 60,
          background: 'transparent',
          border: 'none',
          padding: 0,
          cursor: onClick ? 'pointer' : 'default',
          textAlign: 'center',
          overflow: 'visible',
        }}
      >
        <div
          key={activeSeg.key}
          style={{
            position: 'relative',
            width: '100%',
            height: '100%',
            animation: 'punchCloudPop 0.36s var(--punch-ease) both',
          }}
        >
          <PunchCloudBackdrop />
          <div
            style={{
              position: 'absolute',
              left: '13%',
              right: '14%',
              top: '21%',
              bottom: '28%',
              display: 'flex',
              flexDirection: 'column',
              alignItems: 'center',
              justifyContent: 'center',
              padding: '0 8px',
              pointerEvents: 'none',
            }}
          >
            <div
              style={{
                fontFamily: 'var(--punch-font-mono)',
                fontSize: 10,
                fontWeight: 800,
                letterSpacing: '1.4px',
                color: 'var(--punch-turquoise-text)',
                marginBottom: 4,
              }}
            >
              PUNCH · {activeSeg.label}
            </div>
            <div
              style={{
                fontFamily: 'var(--punch-font-display)',
                fontSize: 15,
                fontWeight: 700,
                lineHeight: 1.28,
                color: 'var(--punch-text)',
              }}
            >
              {activeSeg.cloud}
            </div>
          </div>
        </div>
      </button>

      {/* Standing rigged HTML SVG robot */}
      <button
        type="button"
        onClick={onClick}
        onPointerDown={() => setPressed(true)}
        onPointerUp={() => setPressed(false)}
        onPointerLeave={() => setPressed(false)}
        onPointerCancel={() => setPressed(false)}
        aria-label="Ask Punch — tap to chat"
        data-punch-expression={activeSeg.name}
        style={{
          width,
          background: 'transparent',
          border: 'none',
          padding: 0,
          cursor: onClick ? 'pointer' : 'default',
          display: 'flex',
          flexDirection: 'column',
          alignItems: 'center',
          justifyContent: 'flex-end',
          position: 'relative',
          transform: pressed ? 'scale(0.97)' : 'scale(1)',
          transition: 'transform 0.16s var(--punch-ease)',
          WebkitTapHighlightColor: 'transparent',
        }}
      >
        <div
          style={{
            width,
            height,
            position: 'relative',
            display: 'flex',
            alignItems: 'flex-end',
            justifyContent: 'center',
          }}
        >
          <PunchRobotStageSvg ref={refs} />
        </div>

        <span
          style={{
            marginTop: -6,
            padding: '6px 14px',
            borderRadius: 999,
            background: 'var(--punch-turquoise-soft)',
            border: '1px solid rgba(20, 184, 166, 0.28)',
            fontFamily: 'var(--punch-font-mono)',
            fontSize: 11,
            fontWeight: 700,
            letterSpacing: '1.2px',
            color: 'var(--punch-turquoise-text)',
            textTransform: 'uppercase',
          }}
        >
          Tap to Ask Punch
        </span>
      </button>
    </div>
  );
}
