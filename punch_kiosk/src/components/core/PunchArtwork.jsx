import React, { useId } from 'react';

export const PUNCH_DURATION = 10.04;
export const PUNCH_LOOP_START = 2.0;

/**
 * Hermite spline track evaluator ported directly from the user's robot animation HTML.
 */
function track(keys) {
  const n = keys.length;
  const m = keys.map((k, i) => {
    if (i === 0 || i === n - 1) return 0;
    return (keys[i + 1][1] - keys[i - 1][1]) / (keys[i + 1][0] - keys[i - 1][0]);
  });
  return (t) => {
    if (t <= keys[0][0]) return keys[0][1];
    if (t >= keys[n - 1][0]) return keys[n - 1][1];
    let i = 0;
    while (t >= keys[i + 1][0]) i++;
    const [t1, v1] = keys[i];
    const [t2, v2] = keys[i + 1];
    const h = t2 - t1;
    const s = (t - t1) / h;
    const s2 = s * s;
    const s3 = s2 * s;
    return (
      (2 * s3 - 3 * s2 + 1) * v1 +
      (s3 - 2 * s2 + s) * h * m[i] +
      (-2 * s3 + 3 * s2) * v2 +
      (s3 - s2) * h * m[i + 1]
    );
  };
}

export const PUNCH_TRACKS = {
  bx: track([[0,440],[0.25,392],[0.5,282],[0.75,254],[1.0,226],[1.25,150],[1.5,92],[1.75,35],[2.0,4],[2.25,-2],[2.5,0],[3.0,6],[4.0,14],[5.0,2],[5.7,-6],[6.5,-14],[7.5,-8],[8.0,4],[8.7,14],[9.2,16],[10.04,16]]),
  lean: track([[0,-9],[0.5,-10],[1.0,-10],[1.5,-9],[1.8,-7],[2.0,-5],[2.3,-2],[2.6,0],[10.04,0]]),
  hr: track([[0,0],[0.5,-2],[1.0,-3],[1.5,4],[2.0,4],[2.5,0],[3.0,2],[4.0,5],[5.0,2],[5.7,0],[6.5,-3],[7.5,-2],[8.0,0],[8.4,-6],[9.0,-8],[10.04,-8]]),
  hdx: track([[0,0],[2.5,0],[4,8],[5,2],[6.5,-14],[7.5,-8],[8,0],[8.67,10],[10.04,10]]),
  hdy: track([[0,0],[8,0],[8.67,-5],[10.04,-5]]),
  lsh: track([[0,10],[2.45,12],[2.9,46],[4.4,46],[4.95,12],[5.4,10],[5.7,40],[6.1,58],[7.1,57],[7.5,30],[8.0,10],[8.3,16],[8.7,34],[10.04,34]]),
  lel: track([[0,6],[2.45,8],[2.9,120],[4.4,116],[4.95,8],[5.4,6],[5.7,12],[6.1,10],[7.1,10],[7.5,10],[8.0,6],[8.3,60],[8.7,160],[10.04,162]]),
  lwr: track([[0,0],[2.45,0],[2.9,8],[4.4,0],[4.95,0],[5.7,10],[6.1,26],[7.1,25],[7.5,10],[8.0,0],[8.7,20],[10.04,20]]),
  lop: track([[0,0.15],[2.6,0.15],[2.95,1],[4.4,1],[4.95,0.2],[5.7,0.4],[6.1,1],[7.1,1],[7.5,0.3],[8.3,0.3],[8.7,0.15],[10.04,0.15]]),
  lul: track([[0,1],[2.45,1],[2.9,0.85],[4.4,0.85],[4.95,1],[5.4,1],[6.1,0.5],[7.1,0.5],[7.8,1],[8.7,0.82],[10.04,0.82]]),
  lfl: track([[0,1],[5.4,1],[6.1,0.55],[7.1,0.55],[7.8,1],[8.7,0.85],[10.04,0.85]]),
  lhs: track([[0,1],[5.4,1],[6.1,0.85],[7.1,0.85],[7.8,1],[8.7,0.9],[10.04,0.9]]),
  rsh: track([[0,-11],[5.5,-11],[6.2,-16],[7.2,-14],[8,-11],[10.04,-11]]),
  rel: track([[0,13],[10.04,13]]),
};

export const PUNCH_EXPR_TIMELINE = [
  { t: 0,    name: 'Round', key: 'greet-enter', label: 'GREETING',   cloud: 'Hi there! I am Punch, your ASIET guide.' },
  { t: 2.35, name: 'Happy', key: 'happy-wave',  label: 'WELCOME',    cloud: 'Welcome to ASIET! Tap me to chat.' },
  { t: 5.55, name: 'Round', key: 'point-events',label: 'CAMPUS INFO',cloud: "Look here for Admissions, Labs & Events!" },
  { t: 7.30, name: 'Wink',  key: 'wink-cue',    label: 'QUICK HELP', cloud: 'Need Campus Map directions or fees?' },
  { t: 8.25, name: 'Think', key: 'think-pose',  label: 'THINKING',   cloud: 'Checking B.Tech, IEEE & IEDC updates...' },
];

export const PUNCH_BLINKS = [1.62, 6.85, 9.5];
export const PUNCH_WAVE_WINDOW = [3.0, 4.4];
export const PUNCH_XFADE = 0.12;

export function clamp(v, a = 0, b = 1) {
  return Math.max(a, Math.min(b, v));
}

export function getActiveExprSegment(t) {
  let idx = 0;
  for (let i = 0; i < PUNCH_EXPR_TIMELINE.length; i++) {
    if (t >= PUNCH_EXPR_TIMELINE[i].t) idx = i;
  }
  return idx;
}

export function normalizeExprName(expr) {
  if (!expr) return 'Round';
  const low = String(expr).toLowerCase();
  if (low.includes('think')) return 'Think';
  if (low.includes('wink')) return 'Wink';
  if (low.includes('happy') || low.includes('excit') || low.includes('cheer')) return 'Happy';
  return 'Round';
}

function RobotFaceExpressions({ glowFilter, activeOpacity = { Round: 1, Happy: 0, Wink: 0, Think: 0 }, refs }) {
  return (
    <g
      ref={refs?.face}
      transform="translate(524 529)"
      fill="none"
      stroke="#45e7f9"
      strokeWidth="5"
      strokeLinecap="round"
      strokeLinejoin="round"
      filter={glowFilter}
    >
      {/* ROUND eyes + small smile */}
      <g ref={refs?.Round} style={{ opacity: activeOpacity.Round ?? 1 }}>
        <g ref={refs?.ringEyes}>
          <g transform="translate(-44 -2)">
            <circle r="21" strokeWidth="5.5" />
            <circle cx="-6" cy="-7" r="4" fill="#fff" stroke="none" />
          </g>
          <g transform="translate(46 -4)">
            <circle r="21" strokeWidth="5.5" />
            <circle cx="-5" cy="-8" r="4" fill="#fff" stroke="none" />
          </g>
        </g>
        <path d="M-58 -34 Q-44 -44 -26 -38" strokeWidth="4" />
        <path d="M30 -40 Q48 -44 62 -34" strokeWidth="4" />
        <path d="M-14 42 Q0 52 14 42" strokeWidth="4.5" />
      </g>

      {/* HAPPY: ^ ^ eyes + open smile */}
      <g ref={refs?.Happy} style={{ opacity: activeOpacity.Happy ?? 0 }}>
        <path d="M-64 6 Q-44 -22 -24 6" strokeWidth="5" />
        <path d="M26 6 Q46 -22 66 6" strokeWidth="5" />
        <path d="M-52 -30 Q-40 -38 -22 -34" strokeWidth="4" />
        <path d="M32 -36 Q48 -40 60 -30" strokeWidth="4" />
        <path d="M-19 26 Q0 22 19 26 Q15 48 0 48 Q-15 48 -19 26 Z" fill="#45e7f9" strokeWidth="3" />
      </g>

      {/* WINK */}
      <g ref={refs?.Wink} style={{ opacity: activeOpacity.Wink ?? 0 }}>
        <path d="M-64 4 Q-44 -10 -24 4" strokeWidth="6" />
        <path d="M26 4 Q46 -10 66 4" strokeWidth="6" />
        <path d="M-14 38 Q0 48 14 38" strokeWidth="4.5" />
      </g>

      {/* THINKING */}
      <g ref={refs?.Think} style={{ opacity: activeOpacity.Think ?? 0 }}>
        <path d="M-64 -8 L-26 -2" strokeWidth="5.5" />
        <path d="M-58 8 Q-44 22 -28 10 Z" fill="#45e7f9" strokeWidth="3" />
        <circle cx="46" cy="4" r="13" fill="#45e7f9" stroke="none" />
        <path d="M28 -30 Q48 -44 66 -28" strokeWidth="4" />
        <path d="M-20 42 Q2 34 24 44" strokeWidth="4.5" />
      </g>
    </g>
  );
}

/**
 * Pure-SVG headshot using the exact head + expressions from the user's HTML file.
 */
export function PunchHeadSvg({ expression = 'Round', style = {} }) {
  const uid = useId().replace(/:/g, '');
  const gShell = `gShell_${uid}`;
  const gFace = `gFace_${uid}`;
  const glow = `glow_${uid}`;
  const faceClip = `faceClip_${uid}`;

  const norm = normalizeExprName(expression);
  const opacityMap = {
    Round: norm === 'Round' ? 1 : 0,
    Happy: norm === 'Happy' ? 1 : 0,
    Wink: norm === 'Wink' ? 1 : 0,
    Think: norm === 'Think' ? 1 : 0,
  };

  return (
    <svg
      viewBox="405 446 244 166"
      width="100%"
      height="100%"
      style={{ display: 'block', overflow: 'visible', ...style }}
      aria-hidden="true"
    >
      <defs>
        <linearGradient id={gShell} x1="0" y1="0" x2="1" y2="1">
          <stop offset="0" stopColor="#ffffff" />
          <stop offset=".55" stopColor="#e6e7ee" />
          <stop offset="1" stopColor="#bfc2cd" />
        </linearGradient>
        <linearGradient id={gFace} x1="0" y1="0" x2="1" y2="1">
          <stop offset="0" stopColor="#14181d" />
          <stop offset="1" stopColor="#050709" />
        </linearGradient>
        <filter id={glow} x="-40%" y="-40%" width="180%" height="180%">
          <feGaussianBlur stdDeviation="3.2" result="b" />
          <feMerge>
            <feMergeNode in="b" />
            <feMergeNode in="SourceGraphic" />
          </feMerge>
        </filter>
        <clipPath id={faceClip}>
          <rect x="435" y="468" width="178" height="124" rx="30" />
        </clipPath>
      </defs>

      <g>
        <ellipse cx="419" cy="530" rx="12" ry="33" fill="#aeb4c4" />
        <ellipse cx="419" cy="530" rx="7" ry="26" fill="#4fe0f3" filter={`url(#${glow})`} opacity=".95" />
        <ellipse cx="632" cy="530" rx="12" ry="33" fill="#aeb4c4" />
        <ellipse cx="633" cy="530" rx="7" ry="26" fill="#4fe0f3" filter={`url(#${glow})`} opacity=".95" />

        <rect x="422" y="456" width="204" height="152" rx="48" fill="#c4c6d2" />
        <rect x="422" y="452" width="204" height="150" rx="48" fill={`url(#${gShell})`} />
        <rect x="422" y="452" width="204" height="150" rx="48" fill="none" stroke="#a9acba" strokeWidth="1.2" />

        <rect x="435" y="466" width="178" height="124" rx="30" fill={`url(#${gFace})`} />
        <g clipPath={`url(#${faceClip})`}>
          <path d="M435 466 L560 466 L470 590 L435 590 Z" fill="#fff" opacity=".035" />
          <RobotFaceExpressions glowFilter={`url(#${glow})`} activeOpacity={opacityMap} />
        </g>
      </g>
    </svg>
  );
}

/**
 * Reusable articulated arm SVG hierarchy matching the user's HTML file.
 */
function ArticulatedArm({ idPrefix, armRef, mirrorHand = false, armGradUrl, metalGradUrl }) {
  const handShape = `${idPrefix}_hand`;
  const fingerShape = `${idPrefix}_finger`;
  return (
    <g ref={armRef}>
      <g className="pivot">
        <g className="up">
          <rect x="-14" y="6" width="28" height="90" rx="13" fill={armGradUrl} />
          <rect x="-14" y="26" width="28" height="3" fill="#9a9eaa" opacity=".55" />
        </g>
        <rect x="-16" y="-17" width="32" height="34" rx="11" fill={metalGradUrl} />
        <g className="fore">
          <g className="foreShape">
            <rect x="-12" y="8" width="24" height="90" rx="11" fill={armGradUrl} />
          </g>
          <rect x="-16" y="-14" width="32" height="26" rx="9" fill={metalGradUrl} />
          <g className="hand">
            <g transform={`scale(${mirrorHand ? -1 : 1} 1)`}>
              <use href={`#${handShape}`} />
              <g className="fingers">
                <g className="f f0" transform="translate(-9 24)"><use href={`#${fingerShape}`} /></g>
                <g className="f f1" transform="translate(-3 25)"><use href={`#${fingerShape}`} /></g>
                <g className="f f2" transform="translate(3 25)"><use href={`#${fingerShape}`} /></g>
                <g className="f f3" transform="translate(9 24)"><use href={`#${fingerShape}`} /></g>
                <g className="thumb" transform="translate(11 8)">
                  <g transform="rotate(-30)">
                    <rect x="-3.8" y="0" width="7.6" height="22" rx="3.8" fill={armGradUrl} />
                  </g>
                </g>
              </g>
            </g>
          </g>
        </g>
      </g>
    </g>
  );
}

/**
 * Full-body interactive robot SVG ported directly from the user's HTML code,
 * with transparent backdrop so Punch stands naturally inside the ASIET kiosk.
 */
export const PunchRobotStageSvg = React.forwardRef(function PunchRobotStageSvg(_, ref) {
  const uid = useId().replace(/:/g, '');
  const gShell = `gShell_${uid}`;
  const gBody = `gBody_${uid}`;
  const gLower = `gLower_${uid}`;
  const gMetal = `gMetal_${uid}`;
  const gArm = `gArm_${uid}`;
  const gFace = `gFace_${uid}`;
  const gUI = `gUI_${uid}`;
  const glow = `glow_${uid}`;
  const blur6 = `blur6_${uid}`;
  const faceClip = `faceClip_${uid}`;
  const uiClip = `uiClip_${uid}`;
  const handId = `${uid}_hand`;
  const fingerId = `${uid}_finger`;

  return (
    <svg
      viewBox="270 436 420 644"
      width="100%"
      height="100%"
      style={{ display: 'block', overflow: 'visible' }}
      aria-hidden="true"
    >
      <defs>
        <linearGradient id={gShell} x1="0" y1="0" x2="1" y2="1">
          <stop offset="0" stopColor="#ffffff" />
          <stop offset=".55" stopColor="#e6e7ee" />
          <stop offset="1" stopColor="#bfc2cd" />
        </linearGradient>
        <linearGradient id={gBody} x1="0" y1="0" x2="1" y2="0">
          <stop offset="0" stopColor="#d4d5df" />
          <stop offset=".3" stopColor="#f4f4f8" />
          <stop offset=".68" stopColor="#e2e3eb" />
          <stop offset="1" stopColor="#aeb1c0" />
        </linearGradient>
        <linearGradient id={gLower} x1="0" y1="0" x2="1" y2="0">
          <stop offset="0" stopColor="#d9dce2" />
          <stop offset=".45" stopColor="#e9ebef" />
          <stop offset=".8" stopColor="#c3c9d0" />
          <stop offset="1" stopColor="#8fa5ad" />
        </linearGradient>
        <linearGradient id={gMetal} x1="0" y1="0" x2="1" y2="0">
          <stop offset="0" stopColor="#8b909b" />
          <stop offset=".4" stopColor="#c3c6cf" />
          <stop offset="1" stopColor="#6c717c" />
        </linearGradient>
        <linearGradient id={gArm} x1="0" y1="0" x2="1" y2="0">
          <stop offset="0" stopColor="#cfd0da" />
          <stop offset=".4" stopColor="#f6f6fa" />
          <stop offset="1" stopColor="#b1b4c2" />
        </linearGradient>
        <linearGradient id={gFace} x1="0" y1="0" x2="1" y2="1">
          <stop offset="0" stopColor="#14181d" />
          <stop offset="1" stopColor="#050709" />
        </linearGradient>
        <linearGradient id={gUI} x1="0" y1="0" x2="0" y2="1">
          <stop offset="0" stopColor="#e9f4f5" />
          <stop offset="1" stopColor="#f7fbfb" />
        </linearGradient>
        <filter id={glow} x="-40%" y="-40%" width="180%" height="180%">
          <feGaussianBlur stdDeviation="3.2" result="b" />
          <feMerge>
            <feMergeNode in="b" />
            <feMergeNode in="SourceGraphic" />
          </feMerge>
        </filter>
        <filter id={blur6}>
          <feGaussianBlur stdDeviation="6" />
        </filter>
        <clipPath id={faceClip}>
          <rect x="435" y="468" width="178" height="124" rx="30" />
        </clipPath>
        <clipPath id={uiClip}>
          <rect x="454" y="652" width="120" height="195" rx="9" />
        </clipPath>

        <g id={handId}>
          <rect x="-9" y="-5" width="18" height="11" rx="4" fill={`url(#${gMetal})`} />
          <rect x="-13" y="3" width="26" height="25" rx="9" fill={`url(#${gArm})`} />
        </g>
        <g id={fingerId}>
          <rect x="-3.3" y="0" width="6.6" height="27" rx="3.3" fill={`url(#${gArm})`} />
          <rect x="-3.3" y="9" width="6.6" height="1.6" fill="#6f7580" opacity=".8" />
          <rect x="-3.3" y="18" width="6.6" height="1.6" fill="#6f7580" opacity=".8" />
        </g>
      </defs>

      <g ref={(el) => { if (ref) ref.current.robot = el; }}>
        <ellipse cx="528" cy="1062" rx="128" ry="15" fill="#0f766e" opacity=".18" filter={`url(#${blur6})`} />

        {/* wheels */}
        <rect x="446" y="1038" width="22" height="24" rx="6" fill="#22262c" />
        <rect x="500" y="1044" width="36" height="22" rx="7" fill="#22262c" />
        <rect x="590" y="1038" width="24" height="24" rx="6" fill="#22262c" />

        {/* lower body */}
        <rect x="418" y="918" width="222" height="134" rx="22" fill={`url(#${gLower})`} />
        <path d="M575 928 L575 1046" stroke="#000" strokeOpacity=".12" strokeWidth="2" />
        <path d="M418 1000 Q529 1008 640 1000" stroke="#000" strokeOpacity=".06" strokeWidth="2" fill="none" />

        {/* band */}
        <path d="M418 905 L640 905 L640 922 Q529 934 418 922 Z" fill={`url(#${gMetal})`} />
        <path
          ref={(el) => { if (ref) ref.current.band = el; }}
          d="M425 918 Q529 930 633 918"
          stroke="#6de6ef"
          strokeWidth="4.5"
          strokeLinecap="round"
          fill="none"
          filter={`url(#${glow})`}
        />

        {/* torso */}
        <path d="M438 636 Q438 620 456 620 L606 620 Q624 620 624 636 L640 880 L640 908 L418 908 L418 880 Z" fill={`url(#${gBody})`} />
        <path d="M418 886 Q529 894 640 886" stroke="#000" strokeOpacity=".1" strokeWidth="2" fill="none" />
        <rect x="436" y="617" width="190" height="18" rx="9" fill="#f7f7fb" />
        <rect x="436" y="617" width="190" height="18" rx="9" fill="none" stroke="#b8bbc8" strokeWidth="1.2" />

        {/* touch screen */}
        <rect x="444" y="642" width="142" height="215" rx="17" fill="#1a1e23" />
        <rect x="444" y="642" width="142" height="215" rx="17" fill="none" stroke="#3b424b" strokeWidth="1.4" />
        <rect x="454" y="652" width="120" height="195" rx="9" fill={`url(#${gUI})`} />
        <g clipPath={`url(#${uiClip})`} fontFamily="var(--punch-font-body, sans-serif)">
          <circle cx="468" cy="666" r="7.5" fill="#23407a" />
          <path d="M461 669 Q468 660 475 669 Z" fill="#f08a24" />
          <g fill="#3a4350">
            <rect x="478" y="661" width="40" height="2.4" rx="1.2" />
            <rect x="478" y="666" width="34" height="2.4" rx="1.2" />
            <rect x="478" y="671" width="28" height="2.4" rx="1.2" />
          </g>
          <text x="568" y="668" fontSize="9.5" fontWeight="600" fill="#1f2937" textAnchor="end">ASIET</text>
          <circle cx="545" cy="675" r="1.7" fill="#22b573" />
          <text x="568" y="677" fontSize="4" fill="#6b7280" textAnchor="end">Online</text>

          <text x="461" y="694" fontSize="9.6" fontWeight="700" fill="#1f2937">Welcome, ASIET!</text>
          <text x="461" y="702" fontSize="5.6" fill="#6b7280">How can I help you today?</text>

          <g fontSize="4.8" fill="#374151">
            <rect x="460" y="707" width="35" height="10" rx="5" fill="#fff" stroke="#dbe8e8" strokeWidth=".6" />
            <circle cx="466" cy="712" r="2" fill="#45b9b0" />
            <text x="470" y="713.4">Campus Map</text>
            <rect x="499" y="707" width="27" height="10" rx="5" fill="#fff" stroke="#dbe8e8" strokeWidth=".6" />
            <circle cx="505" cy="712" r="2" fill="#45b9b0" />
            <text x="509" y="713.4">Events</text>
            <rect x="530" y="707" width="36" height="10" rx="5" fill="#fff" stroke="#dbe8e8" strokeWidth=".6" />
            <circle cx="536" cy="712" r="2" fill="#45b9b0" />
            <text x="540" y="713.4">Programs</text>
          </g>

          <text x="460" y="725" fontSize="3.8" fill="#8a94a0" letterSpacing=".6">QUICK ACCESS</text>

          <g fontSize="5.6" fontWeight="700" fill="#1f2937">
            <rect x="460" y="729" width="53" height="39" rx="5" fill="#fff" stroke="#e1ecec" strokeWidth=".7" />
            <rect x="464" y="733" width="9" height="9" rx="2.5" fill="#d7f1ee" />
            <rect x="495" y="732" width="14" height="5" rx="2.5" fill="#eef2f3" />
            <text x="464" y="750">Academics &amp;</text>
            <text x="464" y="757">Programs</text>
            <rect x="464" y="761" width="38" height="1.8" rx=".9" fill="#9aa3ad" />

            <rect x="517" y="729" width="53" height="39" rx="5" fill="#fff" stroke="#e1ecec" strokeWidth=".7" />
            <circle cx="527" cy="738" r="5" fill="#d7f1ee" />
            <rect x="548" y="732" width="18" height="5" rx="2.5" fill="#eef2f3" />
            <text x="521" y="752">Campus Life</text>
            <rect x="521" y="756" width="36" height="1.8" rx=".9" fill="#9aa3ad" />
            <rect x="521" y="760" width="26" height="1.8" rx=".9" fill="#9aa3ad" />

            <rect x="460" y="772" width="53" height="35" rx="5" fill="#fff" stroke="#e1ecec" strokeWidth=".7" />
            <rect x="464" y="776" width="9" height="9" rx="2.5" fill="#d7f1ee" />
            <text x="464" y="793">Events &amp; News</text>
            <rect x="464" y="797" width="36" height="1.8" rx=".9" fill="#9aa3ad" />

            <rect x="517" y="772" width="53" height="35" rx="5" fill="#d9f2ee" stroke="#bfe3dd" strokeWidth=".8" />
            <circle cx="526" cy="781" r="4.5" fill="#bfe8e1" />
            <text x="551" y="780" fontSize="3.6" fill="#2a9d8f" fontWeight="600">Ask me</text>
            <text x="521" y="793">Ask Punch</text>
            <rect x="521" y="797" width="32" height="1.8" rx=".9" fill="#7b8a90" />
          </g>

          <g fill="#cfd8dc">
            <circle cx="490" cy="812" r="1.6" fill="#2fb7a8" />
            <circle cx="497" cy="812" r="1.4" />
            <circle cx="504" cy="812" r="1.4" />
            <circle cx="511" cy="812" r="1.4" />
            <circle cx="518" cy="812" r="1.4" />
            <circle cx="525" cy="812" r="1.4" />
          </g>

          <rect x="454" y="822" width="120" height="25" fill="#fff" />
          <text x="461" y="829" fontSize="3.4" fill="#8a94a0" letterSpacing=".5">PUNCH KIOSK</text>
          <text x="461" y="836" fontSize="6" fontWeight="700" fill="#1f2937">Your AI Receptionist</text>
          <circle cx="464" cy="841" r="1.5" fill="#22b573" />
          <text x="468" y="842.4" fontSize="3.6" fill="#6b7280">Ready · Tap to talk</text>
          <circle cx="555" cy="835" r="7.5" fill="#1fa392" />
          <rect x="553.2" y="830.5" width="3.6" height="7" rx="1.8" fill="#fff" />
          <path d="M551.5 836 Q555 841 558.5 836" stroke="#fff" strokeWidth="1" fill="none" />
        </g>

        <path d="M444 642 L560 642 L444 770 Z" fill="#fff" opacity=".05" />

        {/* neck */}
        <rect x="503" y="600" width="52" height="24" rx="7" fill={`url(#${gMetal})`} />

        {/* HEAD */}
        <g ref={(el) => { if (ref) ref.current.head = el; }}>
          <ellipse cx="419" cy="530" rx="12" ry="33" fill="#aeb4c4" />
          <ellipse cx="419" cy="530" rx="7" ry="26" fill="#4fe0f3" filter={`url(#${glow})`} opacity=".95" />
          <ellipse cx="632" cy="530" rx="12" ry="33" fill="#aeb4c4" />
          <ellipse cx="633" cy="530" rx="7" ry="26" fill="#4fe0f3" filter={`url(#${glow})`} opacity=".95" />
          <rect x="422" y="456" width="204" height="152" rx="48" fill="#c4c6d2" />
          <rect x="422" y="452" width="204" height="150" rx="48" fill={`url(#${gShell})`} />
          <rect x="422" y="452" width="204" height="150" rx="48" fill="none" stroke="#a9acba" strokeWidth="1.2" />
          <rect x="435" y="466" width="178" height="124" rx="30" fill={`url(#${gFace})`} />
          <g clipPath={`url(#${faceClip})`}>
            <path d="M435 466 L560 466 L470 590 L435 590 Z" fill="#fff" opacity=".035" />
            <RobotFaceExpressions
              glowFilter={`url(#${glow})`}
              refs={{
                face: (el) => { if (ref) ref.current.face = el; },
                ringEyes: (el) => { if (ref) ref.current.ringEyes = el; },
                Round: (el) => { if (ref) ref.current.Round = el; },
                Happy: (el) => { if (ref) ref.current.Happy = el; },
                Wink: (el) => { if (ref) ref.current.Wink = el; },
                Think: (el) => { if (ref) ref.current.Think = el; },
              }}
            />
          </g>
        </g>

        {/* ARMS */}
        <ArticulatedArm
          idPrefix={uid}
          armRef={(el) => { if (ref) ref.current.armL = el; }}
          mirrorHand={false}
          armGradUrl={`url(#${gArm})`}
          metalGradUrl={`url(#${gMetal})`}
        />
        <ArticulatedArm
          idPrefix={uid}
          armRef={(el) => { if (ref) ref.current.armR = el; }}
          mirrorHand={true}
          armGradUrl={`url(#${gArm})`}
          metalGradUrl={`url(#${gMetal})`}
        />
      </g>
    </svg>
  );
});

/**
 * Exact sculpted `#cloudShapes` speech cloud from the user's HTML file,
 * rendered in an elevated overlay with expression-synced text inside.
 */
export function PunchCloudBackdrop() {
  const uid = useId().replace(/:/g, '');
  const cloudId = `cloud_${uid}`;
  return (
    <svg
      viewBox="-14 -14 296 226"
      width="100%"
      height="100%"
      style={{ display: 'block', overflow: 'visible', filter: 'drop-shadow(0 12px 26px rgba(15, 118, 110, 0.16))' }}
      aria-hidden="true"
    >
      <defs>
        <g id={cloudId}>
          <ellipse cx="140" cy="108" rx="118" ry="66" />
          <circle cx="68" cy="86" r="44" />
          <circle cx="125" cy="58" r="48" />
          <circle cx="196" cy="62" r="46" />
          <circle cx="240" cy="98" r="40" />
          <circle cx="62" cy="128" r="36" />
          <circle cx="200" cy="140" r="50" />
          <path d="M196 150 C232 160 250 176 252 198 C232 196 206 188 178 172 Z" />
        </g>
      </defs>
      <use href={`#${cloudId}`} fill="#cae5e8" stroke="#cae5e8" strokeWidth="16" strokeLinejoin="round" />
      <use href={`#${cloudId}`} fill="#fbf9fc" />
    </svg>
  );
}
