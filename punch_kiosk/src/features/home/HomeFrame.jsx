import React from 'react';
import { Atmosphere } from './Atmosphere.jsx';
import { Header } from './Header.jsx';
import { Greeting } from './Greeting.jsx';
import { QuickAccess } from './QuickAccess.jsx';
import { Carousel } from './Carousel.jsx';
import { PunchMascot } from '../../components/core/PunchMascot.jsx';
import { AssistantBar } from './AssistantBar.jsx';
import { OnScreenKeyboard } from '../chat/OnScreenKeyboard.jsx';
import { useClock } from '../../hooks/useClock.js';
import { useFaceGreeting } from '../../hooks/useFaceGreeting.js';
import { useSpokenGreeting } from '../../hooks/useSpokenGreeting.js';

/**
 * HomeFrame — Frame A. The default kiosk state: 5 stacked zones filling
 * 1080x1920 (192 + 340 + 660 + 536 + 192).
 */
export function HomeFrame({ onOpenPanel, onOpenChat, lowPower = false, visible = true }) {
  // Live clock (minute ticks) — a kiosk booted in the morning must not still
  // say "Good Morning" in the evening, so `now` can't be frozen at mount.
  const { now } = useClock();
  // Emotion/'s face signal, bridged through Kiosk/greetingd -- see that
  // folder's README. Entirely optional: absent/disconnected just means no
  // personalised greeting and no camera indicator, never a broken Home
  // screen (same "enhancement layer, not a dependency" posture as
  // useSpeechRecognition.js).
  const face = useFaceGreeting();
  useSpokenGreeting(face.greeting, visible);
  const [searchValue, setSearchValue] = React.useState('');
  const [keyboardOpen, setKeyboardOpen] = React.useState(false);

  const submitSearch = (query) => {
    const trimmed = query.trim();
    if (!trimmed) return;
    setKeyboardOpen(false);
    setSearchValue('');
    onOpenChat(trimmed);
  };

  return (
    <div style={{
      width: 1080, height: 1920, background: 'var(--punch-bg)', display: 'flex', flexDirection: 'column',
      overflow: 'hidden', fontFamily: 'var(--punch-font-body)', position: 'relative',
    }}>
      <Atmosphere intensity={55} motion lowPower={lowPower} />
      <Header camera={{ connected: face.connected, analyzing: face.analyzing }} />
      <Greeting onOpenPanel={onOpenPanel} now={now} greeting={face.greeting} />
      <QuickAccess onOpenPanel={onOpenPanel} />
      <Carousel onOpenPanel={onOpenPanel} />
      <PunchMascot onClick={onOpenChat ? () => onOpenChat() : undefined} />

      <div style={{
        position: keyboardOpen ? 'absolute' : 'relative',
        left: 0, right: 0, bottom: 0,
        zIndex: keyboardOpen ? 10 : 2,
        flex: 'none',
        display: 'flex',
        flexDirection: 'column',
        boxShadow: keyboardOpen ? '0 -12px 40px rgba(0,0,0,0.12)' : 'none',
      }}>
        <AssistantBar
          value={searchValue}
          onChange={setSearchValue}
          onFocus={() => setKeyboardOpen(true)}
          onSubmit={submitSearch}
          onMic={() => onOpenChat()}
          solid={keyboardOpen}
        />

        {keyboardOpen && (
          <OnScreenKeyboard
            value={searchValue}
            onChange={setSearchValue}
            onEnter={() => submitSearch(searchValue)}
            onClose={() => setKeyboardOpen(false)}
          />
        )}
      </div>
    </div>
  );
}
