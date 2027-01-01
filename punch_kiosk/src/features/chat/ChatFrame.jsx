import React from 'react';
import { MessageBubble } from '../../components/feedback/MessageBubble.jsx';
import { SearchField } from '../../components/forms/SearchField.jsx';
import { IconButton } from '../../components/core/IconButton.jsx';
import { Icon } from '../../components/core/Icon.jsx';
import { PunchAvatar } from '../../components/core/PunchAvatar.jsx';
import { Tag } from '../../components/feedback/Tag.jsx';
import { Chip } from '../../components/feedback/Chip.jsx';
import { OnScreenKeyboard } from './OnScreenKeyboard.jsx';
import { useSpeechRecognition } from '../../hooks/useSpeechRecognition.js';
import { getResponse, offerNearest, createChatContext, SUGGESTED_QUESTIONS } from '../../data/chatEngine.js';
import { createRagClient, isRagEnabled } from '../../data/ragClient.js';
import { imagesFor } from '../../data/chatImages.js';
import { PhotoLightbox, PhotoTile } from '../../components/core/PhotoLightbox.jsx';
import { REPEAT_REPLY } from '../../data/heard.js';
import { logTurn } from '../../data/testLog.js';

const TYPING_DELAY_MS = 550;
// Asked often, beyond the buttons on screen.
const LIKELY_QUESTIONS = [
  'Who is the principal?', 'Who is the HOD of AI?', 'Who is the HOD of ECE?',
  'Who is the HOD of EEE?', 'Who is the HOD of mechanical?', 'Who is the HOD of civil?',
  'Where is the canteen?', 'Tell me about the hostel',
];
const HISTORY_MESSAGES = 6; // the last three exchanges, for follow-up questions

function ChatHeader({ onBack, soundOn, onToggleSound, largeText, onToggleText }) {
  return (
    <header style={{
      height: 120, flex: 'none', display: 'flex', alignItems: 'center', justifyContent: 'space-between',
      padding: '0 40px', borderBottom: '1px solid var(--punch-border)', background: 'var(--punch-surface)', zIndex: 2,
    }}>
      {/* minHeight 48: comfortably above the 44px touch-target floor */}
      <button onClick={onBack} style={{ display: 'inline-flex', alignItems: 'center', gap: 8, background: 'none', border: 'none', cursor: 'pointer', padding: '12px 24px 12px 12px', minHeight: 72, borderRadius: 16 }}>
        <Icon name="arrow-left" size={28} color="var(--punch-text-secondary)" />
        <span style={{ fontFamily: 'var(--punch-font-body)', fontSize: 20, fontWeight: 600, color: 'var(--punch-text-secondary)' }}>Back</span>
      </button>
      <div style={{ display: 'flex', alignItems: 'center', gap: 12 }}>
        <PunchAvatar
          size={50}
          background="var(--punch-turquoise-soft)"
          style={{
            border: '2px solid rgba(20, 184, 166, 0.28)',
            boxShadow: '0 4px 12px rgba(20, 184, 166, 0.14)',
          }}
        />
        <div>
          <div style={{ fontFamily: 'var(--punch-font-display)', fontSize: 22, fontWeight: 700, color: 'var(--punch-text)' }}>Ask Punch</div>
          <div style={{ fontFamily: 'var(--punch-font-body)', fontSize: 13, color: 'var(--punch-text-muted)' }}>AI Receptionist · ASIET, Kalady</div>
        </div>
      </div>
      <div style={{ display: 'flex', alignItems: 'center', gap: 12 }}>
        {/* Replies are read aloud unless the visitor mutes them. */}
        <IconButton
          icon={soundOn ? 'volume-2' : 'volume-x'}
          size={48}
          variant="flat"
          active={soundOn}
          ariaLabel={soundOn ? 'Stop reading replies aloud' : 'Read replies aloud'}
          onClick={onToggleSound}
        />
        <IconButton
          icon="text-size"
          size={48}
          variant="flat"
          active={largeText}
          ariaLabel={largeText ? 'Use normal text size' : 'Use larger text'}
          onClick={onToggleText}
          style={largeText ? { border: '2px solid var(--punch-turquoise)' } : {}}
        />
        <Tag variant="turquoise" style={{ borderRadius: 8 }}>AI</Tag>
      </div>
    </header>
  );
}

function EmptyState({ onAsk }) {
  return (
    <div style={{ display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center', height: '100%', textAlign: 'center', gap: 8 }}>
      <PunchAvatar
        size={128}
        background="var(--punch-gradient-empty-icon)"
        style={{
          marginBottom: 8,
          border: '3px solid rgba(20, 184, 166, 0.3)',
          boxShadow: '0 10px 28px rgba(20, 184, 166, 0.18)',
        }}
      />
      <h2 style={{ fontFamily: 'var(--punch-font-display)', fontSize: 38, fontWeight: 800, color: 'var(--punch-text)', margin: 0 }}>Hi, I'm Punch!</h2>
      <div style={{ fontFamily: 'var(--punch-font-body)', fontSize: 19, color: 'var(--punch-text-secondary)', marginBottom: 28 }}>Your AI guide to ASIET, Kalady</div>
      <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 16, width: '100%', maxWidth: 760 }}>
        {SUGGESTED_QUESTIONS.map((c) => (
          <Chip key={c.label} label={c.label} icon={c.icon} variant="box" onClick={() => onAsk(c.label)} />
        ))}
      </div>
      {isRagEnabled() && (
        <div style={{ fontFamily: 'var(--punch-font-body)', fontSize: 14, color: 'var(--punch-text-muted)', marginTop: 24 }}>
          Some questions are answered by an online AI service. Please don't share personal details.
        </div>
      )}
    </div>
  );
}

// A lone photo gets more room; people are shown upright.
function PhotoRow({ images, onOpen }) {
  const size = images[0].person ? { width: 190, height: 230 } : images.length === 1 ? { width: 460, height: 290 } : { width: 290, height: 200 };
  return (
    <div style={{ display: 'flex', gap: 12, marginLeft: 52, animation: 'fadeInUp 0.4s var(--punch-ease)' }}>
      {images.map((p, i) => (
        <PhotoTile key={p.src} {...p} position={p.person ? 'top' : 'center'} onOpen={() => onOpen(images, i)} style={{ ...size, borderRadius: 18 }} />
      ))}
    </div>
  );
}

export function ChatFrame({ onBack, initialQuery = '', onShowOnMap }) {
  const [messages, setMessages] = React.useState([]);
  const [input, setInput] = React.useState('');
  const [typing, setTyping] = React.useState(false);
  const [lightbox, setLightbox] = React.useState(null);
  const [keyboardOpen, setKeyboardOpen] = React.useState(false);
  // Accessibility: larger message text (via --punch-chat-text-scale, see
  // MessageBubble.jsx) and reading every reply aloud, not just voice-
  // initiated ones (Speech/notes.md's original rule -- typed questions
  // stay silent -- is a good default, but this is a visitor's explicit
  // opt-in override of it, not a change to that default).
  const [largeText, setLargeText] = React.useState(false);
  const [soundOn, setSoundOn] = React.useState(true);
  // A ref, so a reply already on its way sees a mute pressed meanwhile.
  const soundOnRef = React.useRef(true);
  const scrollRef = React.useRef(null);

  // speech.speak() is only ever called from inside sendMessage, once the
  // reply is known -- but sendMessage has to exist before useSpeechRecognition
  // can be constructed (its onResult callback calls sendMessage). A ref
  // breaks that circularity without adding speech to sendMessage's own
  // useCallback deps (which would redefine sendMessage, and therefore
  // re-run the speech hook's effects, on every backend/listening change).
  const speechRef = React.useRef(null);

  // Session memory (chatEngine.js's createChatContext/getResponse) —
  // scoped to this ChatFrame instance's lifetime, same as `messages`: it
  // resets whenever a visitor backs out to Home and reopens "Ask Punch",
  // which is exactly the boundary a fresh conversation should reset at.
  const chatContextRef = React.useRef(createChatContext());

  // punch-ragd (Kiosk/ragd/) — the retrieval-grounded fallback. Null unless
  // the kiosk was built with VITE_RAG_WS_URL set, so a build without it
  // behaves exactly as it did before this service existed. One socket per
  // open "Ask Punch" session, closed on unmount alongside `messages` and the
  // chat context, which reset at the same boundary.
  const ragRef = React.useRef(null);
  React.useEffect(() => {
    ragRef.current = createRagClient();
    return () => { ragRef.current?.close(); ragRef.current = null; };
  }, []);

  // Every turn gets an id so that a streamed reply stays under its own
  // question even if the visitor asks another one meanwhile.
  const turnRef = React.useRef(0);
  // The turn the visitor cut off by tapping the mic: nothing more of it is spoken.
  const mutedTurnRef = React.useRef(0);
  const messagesRef = React.useRef(messages);
  React.useEffect(() => { messagesRef.current = messages; }, [messages]);

  const showReply = React.useCallback((turn, text, extra) => {
    setMessages((m) => {
      const bubble = { role: 'punch', text, turn, ...extra };
      const at = m.findIndex((x) => x.turn === turn && x.role === 'punch');
      if (at >= 0) return m.map((x, i) => (i === at ? bubble : x));
      const asked = m.findIndex((x) => x.turn === turn && x.role === 'user');
      return [...m.slice(0, asked + 1), bubble, ...m.slice(asked + 1)];
    });
  }, []);

  const sendMessage = React.useCallback((text, { viaVoice = false } = {}) => {
    const trimmed = text.trim();
    if (!trimmed) return;
    const turn = ++turnRef.current;
    // Turns marked private (a visitor in distress) are never sent onward.
    const history = messagesRef.current
      .filter((m) => !m.private)
      .slice(-HISTORY_MESSAGES)
      .map((m) => ({ role: m.role === 'user' ? 'user' : 'assistant', text: m.text }));
    speechRef.current?.clearSpeech();
    setMessages((m) => [...m, { role: 'user', text: trimmed, turn }]);
    setInput('');
    setTyping(true);
    // Every reply is read aloud, typed or spoken, until the visitor mutes it.
    const say = (sentence) => {
      if (soundOnRef.current && turn === turnRef.current && turn !== mutedTurnRef.current) {
        speechRef.current?.speak(sentence);
      }
    };
    // Speech/notes.md "Latency flags": for a voice question, start the
    // reply (and TTS) immediately instead of stacking the artificial
    // typing delay on top of real STT latency the visitor already waited
    // through. Typed questions keep the deliberate delay -- it reads as
    // "Punch is thinking" rather than an instant, robotic reply.
    const delay = viaVoice ? 0 : TYPING_DELAY_MS;
    const { reply, context, matched, rule, action, asked, options, images } = getResponse(trimmed, chatContextRef.current);
    chatContextRef.current = context;
    // A rule's answer is known already: make its audio during the typing delay.
    if (matched && soundOnRef.current && rule !== 'safety') speechRef.current?.prepare(reply);
    window.setTimeout(async () => {

      // The rules answered: show it immediately and never involve
      // punch-ragd. Anything a rule can answer is faster here and exactly
      // correct, which is the whole reason the RAG layer sits behind them
      // (Kiosk/ragd/README.md).
      let finalReply = reply;
      let streamed = '';
      let choices = options;
      let answeredBy = matched ? rule : 'no-model';
      if (!matched && ragRef.current?.available) {
        // No rule matched. punch-ragd sends the answer a sentence at a time;
        // if it refuses or cannot be reached, `reply` (the fallback
        // sentence) is what the visitor gets.
        const answer = await ragRef.current.ask(asked || trimmed, {
          history,
          onChunk: (sentence) => {
            streamed = `${streamed} ${sentence}`.trim();
            if (turn === turnRef.current) setTyping(false);
            showReply(turn, streamed);
            say(sentence);
          },
        });
        // Keep what the visitor has already seen if the link drops midway.
        finalReply = answer?.reply || streamed || reply;
        if (answer || streamed) answeredBy = streamed || answer.grounded ? 'model' : 'model-declined';
      }
      // Nobody could answer: offer the nearest questions instead of a dead end.
      if (!matched && !streamed && turn === turnRef.current) {
        const near = offerNearest(asked || trimmed, chatContextRef.current);
        if (near) {
          chatContextRef.current = near.context;
          finalReply = near.reply;
          choices = near.options;
          answeredBy = 'did-you-mean';
        }
      }
      logTurn({ question: trimmed, reply: finalReply, answeredBy, viaVoice, recogniser: viaVoice ? speechRef.current?.backend : undefined });

      const sensitive = rule === 'safety' || rule === 'emergency';
      showReply(turn, finalReply, sensitive ? { private: true } : { action, options: choices, images: matched ? images : answeredBy === 'model' ? imagesFor(asked || trimmed) : undefined });
      if (sensitive) {
        setMessages((m) => m.map((x) => (x.turn === turn ? { ...x, private: true } : x)));
      }
      if (turn === turnRef.current) setTyping(false);
      // A visitor who typed something private is not answered out loud in a hall.
      if (!streamed && !(rule === 'safety' && !viaVoice)) say(finalReply);
    }, delay);
  }, [showReply]);

  // Speech that did not come through: say so instead of guessing. Kept out of
  // the history sent to the model.
  const askToRepeat = React.useCallback(() => {
    setMessages((m) => [...m, { role: 'punch', text: REPEAT_REPLY, turn: `repeat-${m.length}`, private: true }]);
    logTurn({ question: '', reply: REPEAT_REPLY, answeredBy: 'repeat', viaVoice: true, recogniser: speechRef.current?.backend });
    if (soundOnRef.current) speechRef.current?.speak(REPEAT_REPLY);
  }, []);

  const speech = useSpeechRecognition({
    onResult: (transcript) => sendMessage(transcript, { viaVoice: true }),
    onUnclear: askToRepeat,
  });
  React.useEffect(() => { speechRef.current = speech; }, [speech]);

  // Make the audio for the likeliest answers while nobody is asking. It is
  // saved on disk, so from then on these are spoken without any wait.
  React.useEffect(() => {
    if (speech.backend !== 'local') return;
    const likely = [...SUGGESTED_QUESTIONS.map((q) => q.label), ...LIKELY_QUESTIONS];
    likely.forEach((question) => {
      const { reply, matched } = getResponse(question, createChatContext());
      if (matched) speech.prepare(reply, { background: true });
    });
  }, [speech.backend, speech.prepare]);

  // Lets the home screen's search bar feel instant: a query typed there
  // arrives here pre-filled and gets sent the moment this frame mounts.
  // Guarded with a ref (not just an empty dep array) because StrictMode
  // double-invokes mount effects in dev, which would otherwise send it twice.
  const sentInitialQuery = React.useRef(false);
  React.useEffect(() => {
    if (initialQuery && !sentInitialQuery.current) {
      sentInitialQuery.current = true;
      sendMessage(initialQuery);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  React.useEffect(() => {
    scrollRef.current?.scrollTo({ top: scrollRef.current.scrollHeight, behavior: 'smooth' });
  }, [messages, typing, keyboardOpen]);

  return (
    <div style={{
      width: 1080, height: 1920, background: 'var(--punch-bg)', display: 'flex', flexDirection: 'column',
      overflow: 'hidden', fontFamily: 'var(--punch-font-body)', position: 'relative',
      '--punch-chat-text-scale': largeText ? 1.35 : 1,
    }}>
      <ChatHeader
        onBack={onBack}
        soundOn={soundOn}
        onToggleSound={() => {
          soundOnRef.current = !soundOnRef.current;
          setSoundOn(soundOnRef.current);
          if (!soundOnRef.current) speechRef.current?.clearSpeech();
        }}
        largeText={largeText}
        onToggleText={() => setLargeText((v) => !v)}
      />

      <div ref={scrollRef} style={{ flex: 1, minHeight: 0, overflowY: 'auto', padding: '32px 40px' }}>
        {messages.length === 0
          ? <EmptyState onAsk={sendMessage} />
          : (
            <div style={{ display: 'flex', flexDirection: 'column', gap: 20, justifyContent: 'flex-end', minHeight: '100%' }}>
              {messages.map((m, i) => (
                <React.Fragment key={i}>
                  <MessageBubble role={m.role} text={m.text} />
                  {m.images?.length > 0 && <PhotoRow images={m.images} onOpen={(photos, start) => setLightbox({ photos, start })} />}
                  {m.action?.type === 'map' && (
                    <button
                      onClick={() => onShowOnMap?.(m.action)}
                      style={{
                        alignSelf: 'flex-start', marginLeft: 52, minHeight: 72, padding: '0 32px', display: 'inline-flex', alignItems: 'center', gap: 10,
                        borderRadius: 'var(--punch-radius-pill)', border: 'none', background: 'var(--punch-turquoise-text)', color: '#FFFFFF',
                        fontFamily: 'var(--punch-font-body)', fontSize: 18, fontWeight: 600, cursor: 'pointer',
                      }}
                    >
                      <Icon name="map-pin" size={20} color="#FFFFFF" />Show me the way
                    </button>
                  )}
                  {/* Only under the newest reply: an old offer is no longer open. */}
                  {m.options && i === messages.length - 1 && (
                    <div style={{ display: 'flex', flexDirection: 'column', alignItems: 'flex-start', gap: 12, marginLeft: 52 }}>
                      {m.options.map((option) => (
                        <Chip key={option} label={option} icon="search" onClick={() => sendMessage(option)} />
                      ))}
                      <Chip label="None of these" icon="x" onClick={() => sendMessage('None of these')} />
                    </div>
                  )}
                </React.Fragment>
              ))}
              {typing && <MessageBubble role="punch" typing />}
            </div>
          )}
      </div>

      <footer style={{ height: 120, flex: 'none', display: 'flex', alignItems: 'center', gap: 16, padding: '0 32px', borderTop: '1px solid var(--punch-border)', background: 'var(--punch-surface)', position: 'relative', zIndex: 2 }}>
        <div style={{ flex: 1 }}>
          <SearchField
            placeholder={speech.speaking ? 'Tap the mic to interrupt' : 'Ask Punch anything...'}
            showIcon={false}
            value={input}
            onChange={setInput}
            onFocus={() => setKeyboardOpen(true)}
            onKeyDown={(e) => { if (e.key === 'Enter') sendMessage(input); }}
          />
        </div>
        {speech.isSupported && (
          <IconButton
            icon="mic"
            size={60}
            variant={speech.listening ? 'solid' : 'flat'}
            active={speech.listening}
            pulse={speech.listening}
            ariaLabel={speech.speaking ? 'Stop Punch and speak' : 'Voice input'}
            // The mic is never open while Punch is talking (it would hear
            // itself). Tapping it then stops the talking and starts listening.
            onClick={() => {
              if (speech.listening) { speech.stop(); return; }
              mutedTurnRef.current = turnRef.current;
              speech.start();
            }}
            style={{ flex: 'none' }}
          />
        )}
        <IconButton icon="send" size={60} active={input.trim().length > 0} ariaLabel="Send" onClick={() => sendMessage(input)} style={{ flex: 'none' }} />
      </footer>

      {lightbox && <PhotoLightbox {...lightbox} onClose={() => setLightbox(null)} />}

      {keyboardOpen && (
        <OnScreenKeyboard
          value={input}
          onChange={setInput}
          onEnter={() => sendMessage(input)}
          onClose={() => setKeyboardOpen(false)}
        />
      )}
    </div>
  );
}
