import React from 'react';
import { HomeFrame } from './features/home/HomeFrame.jsx';
import { ChatFrame } from './features/chat/ChatFrame.jsx';
import { AcademicsPanel } from './features/detail/panels/AcademicsPanel.jsx';
import { CampusPanel } from './features/detail/panels/CampusPanel.jsx';
import { AboutPanel } from './features/detail/panels/AboutPanel.jsx';
import { EventsPanel } from './features/detail/panels/EventsPanel.jsx';
import { AdmissionsPanel } from './features/detail/panels/AdmissionsPanel.jsx';
import { MapPanel } from './features/detail/panels/MapPanel.jsx';
import { GrievancePanel } from './features/detail/panels/GrievancePanel.jsx';
import { PlacementPanel } from './features/detail/panels/PlacementPanel.jsx';
import { useKioskScale } from './hooks/useKioskScale.js';
import { usePerformanceMode, flags } from './hooks/usePerformanceMode.js';
import { FpsCounter } from './components/debug/FpsCounter.jsx';
import { ErrorBoundary } from './components/core/ErrorBoundary.jsx';

const PANELS = {
  academics: AcademicsPanel,
  campus: CampusPanel,
  about: AboutPanel,
  events: EventsPanel,
  admissions: AdmissionsPanel,
  map: MapPanel,
  grievance: GrievancePanel,
  placement: PlacementPanel,
};

// Return to the Home attract screen (and drop any previous visitor's chat)
// after this long with no touches. Generous enough to read a long panel.
const IDLE_RESET_MS = 180000;

export function App() {
  const frameRef = useKioskScale();
  // ?lowPower=true, or a failed frame-time self-benchmark, swaps the
  // Atmosphere blur layers for a static wash (Pi 5 GPU headroom).
  const lowPower = usePerformanceMode();
  const [view, setView] = React.useState('home'); // 'home' | 'chat' | panel key
  const [pendingQuery, setPendingQuery] = React.useState('');
  // Destination the chat asked the campus map to route to, if any.
  const [mapTarget, setMapTarget] = React.useState(null);
  // Overlay being dismissed — kept mounted (same element, no remount) while
  // slideDownOut plays, so Back gets a real exit transition.
  const [closing, setClosing] = React.useState(null);
  // Bumped on idle reset to remount HomeFrame (clears search text / keyboard).
  const [homeEpoch, setHomeEpoch] = React.useState(0);

  const goHome = () => {
    if (view !== 'home') setClosing(view);
    setView('home');
  };
  const openChat = (query = '') => {
    setClosing(null);
    setPendingQuery(typeof query === 'string' ? query : '');
    setView('chat');
  };
  const openPanel = (key) => {
    if (key === 'chat') return openChat();
    setClosing(null);
    setMapTarget(null);
    setView(key);
  };
  const showOnMap = (target) => {
    setClosing(null);
    setMapTarget(target);
    setView('map');
  };

  const resetToHome = React.useCallback(() => {
    setView('home');
    setClosing(null);
    setPendingQuery('');
    setMapTarget(null);
    setHomeEpoch((e) => e + 1);
  }, []);

  // Idle reset: any touch re-arms the timer; on expiry snap straight to a
  // fresh Home (no exit animation — nobody is watching, and the next visitor
  // must never see the previous visitor's conversation).
  React.useEffect(() => {
    let timer;
    const arm = () => { clearTimeout(timer); timer = setTimeout(resetToHome, IDLE_RESET_MS); };
    const onMessage = (e) => {
      if (e.origin === window.location.origin && e.data?.type === 'punch:activity') arm();
    };
    window.addEventListener('pointerdown', arm);
    window.addEventListener('message', onMessage);
    arm();
    return () => {
      clearTimeout(timer);
      window.removeEventListener('pointerdown', arm);
      window.removeEventListener('message', onMessage);
    };
  }, [resetToHome]);

  // Backstop for the exit animation: if animationend never fires (e.g.
  // prefers-reduced-motion strips all animations), still unmount the overlay.
  React.useEffect(() => {
    if (!closing) return;
    const t = setTimeout(() => setClosing(null), 450);
    return () => clearTimeout(t);
  }, [closing]);

  // One overlay layer, keyed by which view it shows. When the user goes Home,
  // `view` flips but the key stays the same, so React keeps the element alive
  // and only the animation changes (slideUpIn -> slideDownOut).
  const overlayKey = view !== 'home' ? view : closing;
  const isClosing = view === 'home' && !!closing;
  const OverlayPanel = overlayKey && overlayKey !== 'chat' ? PANELS[overlayKey] : null;

  return (
    <div id="punch-stage">
      <div id="punch-frame" ref={frameRef}>
        <ErrorBoundary onReset={resetToHome}>
          <div className="punch-layer" style={{ zIndex: 1 }}>
            <HomeFrame key={homeEpoch} onOpenPanel={openPanel} onOpenChat={openChat} lowPower={lowPower} visible={view === 'home'} />
          </div>

          {overlayKey && (
            <div
              key={overlayKey}
              className="punch-layer"
              style={{
                zIndex: 2,
                animation: `${isClosing ? 'slideDownOut 0.36s' : 'slideUpIn 0.42s'} cubic-bezier(0.4,0,0.2,1) both`,
                pointerEvents: isClosing ? 'none' : 'auto',
              }}
              onAnimationEnd={isClosing ? () => setClosing(null) : undefined}
            >
              {overlayKey === 'chat'
                ? <ChatFrame onBack={goHome} initialQuery={pendingQuery} onShowOnMap={showOnMap} />
                : OverlayPanel && <OverlayPanel onBack={goHome} onAskPunch={openChat} onOpenPanel={openPanel} target={mapTarget} />}
            </div>
          )}
        </ErrorBoundary>

        {flags.debug && <FpsCounter lowPower={lowPower} lowPowerForced={flags.lowPowerForced} />}
      </div>
    </div>
  );
}
