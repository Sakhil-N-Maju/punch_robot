import { useCallback, useEffect, useRef, useState } from 'react';
import { isUnclear } from '../data/heard.js';

// punch-speechd (Speech/speechd.py) listens here -- see Speech/protocol.py
// for the wire format both sides implement. Localhost only: this bridge is
// never meant to leave the robot, see Speech/notes.md "Interaction model".
const SPEECHD_URL =
  // 127.0.0.1, not localhost: Windows tries localhost over IPv6 first and takes
  // about two seconds to give up, longer than HELLO_TIMEOUT_MS below.
  import.meta.env?.VITE_SPEECHD_URL || 'ws://127.0.0.1:8765';
// Set by speechPlugin.js when the robot's own voice is there or on its way.
// Replies then wait for it, so a visitor never hears two different voices.
const OWN_VOICE = import.meta.env?.VITE_PUNCH_SPEECH === '1';
const STALE_MS = 15000; // a reply that waited longer than this is not read out
const WATCH_MS = 1000;
// Symbols a voice reads badly (arrows in menu paths).
const forVoice = (raw) => raw.replace(/\s*→\s*/g, ', then ');
const HELLO_TIMEOUT_MS = OWN_VOICE ? 6000 : 1500; // give the local service this long to prove it's real before falling back
const LOST_AFTER_MS = 5000;
const SUPERSEDED = 1012; // close code from Speech/ws_server.py: a newer connection took over
const RECONNECT_DELAYS_MS = [500, 2000, 4000, 8000, 8000]; // last value repeats -- see notes.md "Mid-session drop"
// Some browsers report a sentence several times as it grows. It counts as
// finished once it has stayed the same this long, or listening ends.
const SETTLE_MS = 1200;

/**
 * useSpeechRecognition — voice input/output for the kiosk chat.
 *
 * Tries three backends, in order, and settles on the first that works for
 * the lifetime of this hook instance:
 *
 *   1. "local"    punch-speechd over a localhost WebSocket -- the real
 *                 on-robot path (Vosk STT + Piper TTS). Confirmed by a
 *                 "hello" handshake (Speech/protocol.py), not just "a
 *                 socket connected", so a stray unrelated service on 8765
 *                 can't be mistaken for it.
 *   2. "webspeech" the browser's Web Speech API -- dev machines only.
 *                 Speech/notes.md "Why not the Web Speech API alone":
 *                 stock Chromium on the robot ships without this, and it
 *                 phones home to Google, which a public campus kiosk
 *                 shouldn't do.
 *   3. unsupported  neither is available -- isSupported=false, callers
 *                 fall back to the on-screen keyboard. Exactly today's
 *                 behavior on unsupported browsers: never a dead button.
 *
 * Same return shape regardless of backend ({isSupported, listening, start,
 * stop, speak, speaking}), so ChatFrame.jsx doesn't need to know which one
 * is active -- per the "Graceful failure" section of Speech/notes.md.
 */
export function useSpeechRecognition({ onResult, onUnclear } = {}) {
  const [isSupported, setIsSupported] = useState(false);
  const [listening, setListening] = useState(false);
  const [speaking, setSpeaking] = useState(false);
  const [backend, setBackend] = useState(null); // 'local' | 'webspeech' | null

  const onResultRef = useRef(onResult);
  useEffect(() => { onResultRef.current = onResult; });
  const onUnclearRef = useRef(onUnclear);
  useEffect(() => { onUnclearRef.current = onUnclear; });

  // Set when the visitor presses the mic again to cancel.
  const stoppedRef = useRef(false);

  // Every transcript goes through here, whichever backend heard it.
  const deliver = useCallback((text, confidence) => {
    // Cancelled before saying anything: nothing to ask them to repeat.
    if (stoppedRef.current && !text) return;
    if (isUnclear(text, confidence)) onUnclearRef.current?.();
    else onResultRef.current?.(text);
  }, []);

  const wsRef = useRef(null);
  const webSpeechRef = useRef(null);
  const localRef = useRef(false); // punch-speechd has said hello
  const queuedAtRef = useRef(0);
  const watchTimerRef = useRef(null);
  const helloTimerRef = useRef(null);
  const lostTimerRef = useRef(null);
  const reconnectAttemptRef = useRef(0);
  const reconnectTimerRef = useRef(null);
  const mountedRef = useRef(true);
  // punch-speechd says one thing at a time and refuses the next while busy,
  // so sentences of a streamed answer wait their turn here.
  const speakQueueRef = useRef([]);
  const sayingRef = useRef(false);

  const sayNext = useCallback(() => {
    if (sayingRef.current || wsRef.current?.readyState !== WebSocket.OPEN) return;
    const text = speakQueueRef.current.shift();
    if (!text) { setSpeaking(false); return; }
    sayingRef.current = true;
    setSpeaking(true);
    wsRef.current.send(JSON.stringify({ type: 'speak', text }));
  }, []);

  const dropSpeech = useCallback(() => {
    speakQueueRef.current = [];
    sayingRef.current = false;
    setSpeaking(false);
  }, []);

  // ---- local backend (punch-speechd) ----------------------------------
  // punch-speechd serves one connection, the newest. A socket we are done with
  // must go quietly: if its close still asked for a reconnect, that one would
  // push out its replacement, which would reconnect in turn, for ever.
  const releaseLocal = useCallback(() => {
    window.clearTimeout(reconnectTimerRef.current);
    window.clearTimeout(helloTimerRef.current);
    const ws = wsRef.current;
    wsRef.current = null;
    localRef.current = false;
    if (!ws) return;
    ws.onmessage = null;
    ws.onclose = null;
    ws.close();
  }, []);

  const connectLocal = useCallback((isReconnect) => {
    releaseLocal();
    let settledInitialAttempt = false;
    const ws = new WebSocket(SPEECHD_URL);
    wsRef.current = ws;

    const helloTimer = isReconnect ? null : window.setTimeout(() => {
      if (!settledInitialAttempt) {
        settledInitialAttempt = true;
        ws.onclose = null; // a socket we gave up on, not a working one that dropped
        ws.close();
        connectWebSpeechFallback();
      }
    }, HELLO_TIMEOUT_MS);
    helloTimerRef.current = helloTimer;

    ws.onmessage = (event) => {
      let msg;
      try {
        msg = JSON.parse(event.data);
      } catch {
        return; // malformed frame -- ignore, don't crash the kiosk over it
      }
      switch (msg.type) {
        case 'hello':
          if (msg.service !== 'punch-speechd') return; // not our service -- let the timeout fall through
          if (helloTimer) window.clearTimeout(helloTimer);
          settledInitialAttempt = true;
          reconnectAttemptRef.current = 0;
          localRef.current = true;
          window.clearTimeout(lostTimerRef.current);
          if (mountedRef.current) {
            if (Date.now() - queuedAtRef.current > STALE_MS) speakQueueRef.current = [];
            setBackend('local');
            setIsSupported(true);
            sayNext(); // sentences that were waiting when the link dropped
          }
          break;
        case 'listening_started':
          setListening(true);
          break;
        case 'listening_stopped':
          setListening(false);
          break;
        case 'transcript':
          deliver(msg.text, 0);
          break;
        case 'speaking_started':
          setSpeaking(true);
          break;
        case 'speaking_finished':
          sayingRef.current = false;
          sayNext();
          break;
        case 'error':
          // Recoverable by design (Speech/protocol.py) -- the session stays
          // open. Nothing for the kiosk UI to do; a stuck listening/speaking
          // flag would be the only real symptom, and the server always
          // pairs a start with a stopped/finished, or an error instead.
          console.warn('[punch-speechd]', msg.message);
          // A refused or failed "speak" sends no speaking_finished.
          if (/speak/i.test(msg.message || '')) dropSpeech();
          break;
        default:
          break;
      }
    };

    ws.onclose = (event) => {
      if (helloTimer) window.clearTimeout(helloTimer);
      localRef.current = false;
      setListening(false);
      sayingRef.current = false;
      setSpeaking(false);
      if (!settledInitialAttempt) {
        // Never got a hello at all -- treat like a failed initial connect.
        settledInitialAttempt = true;
        connectWebSpeechFallback();
        return;
      }
      if (event.code === SUPERSEDED) {
        // The kiosk is open in another tab, which has the voice now. Taking it
        // straight back would start a tug of war; wait until this tab is used.
        dropSpeech();
        const takeBack = () => {
          window.removeEventListener('pointerdown', takeBack);
          window.removeEventListener('focus', takeBack);
          if (mountedRef.current && wsRef.current === ws) connectLocal(true);
        };
        window.addEventListener('pointerdown', takeBack);
        window.addEventListener('focus', takeBack);
        return;
      }
      // Was working, then dropped (service crash or restart, Speech/notes.md
      // "Mid-session drop"). Reconnect, and take the mic button away only if
      // that does not work soon, so a short drop does not make it blink.
      window.clearTimeout(lostTimerRef.current);
      lostTimerRef.current = window.setTimeout(() => {
        if (!mountedRef.current || localRef.current) return;
        dropSpeech();
        setIsSupported(false);
        setBackend(null);
      }, LOST_AFTER_MS);
      const delay = RECONNECT_DELAYS_MS[Math.min(reconnectAttemptRef.current, RECONNECT_DELAYS_MS.length - 1)];
      reconnectAttemptRef.current += 1;
      reconnectTimerRef.current = window.setTimeout(() => {
        if (mountedRef.current) connectLocal(true);
      }, delay);
    };

    ws.onerror = () => {
      // onclose always follows onerror for a WebSocket -- no separate
      // handling needed, this just stops it being an "unhandled" event.
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  // The speech service can take longer to load than the page. While on the
  // browser's own voice, keep looking and switch over when it answers.
  const watchForService = useCallback(() => {
    window.clearTimeout(watchTimerRef.current);
    watchTimerRef.current = window.setTimeout(() => {
      if (!mountedRef.current || localRef.current) return;
      const probe = new WebSocket(SPEECHD_URL);
      probe.onmessage = (event) => {
        let msg;
        try { msg = JSON.parse(event.data); } catch { return; }
        if (msg.service !== 'punch-speechd') return;
        probe.onclose = null;
        probe.close();
        if (!mountedRef.current || localRef.current) return;
        // Let the browser finish what it is saying before the voice changes.
        if (window.speechSynthesis?.speaking) { watchForService(); return; }
        webSpeechRef.current?.abort();
        webSpeechRef.current = null;
        window.speechSynthesis?.cancel();
        setListening(false);
        setSpeaking(false);
        connectLocal(false);
      };
      probe.onclose = () => watchForService();
    }, WATCH_MS);
  }, [connectLocal]);

  // The browser's own voice: a dev machine without the robot's voice.
  const speakInBrowser = useCallback((text) => {
    if (typeof window === 'undefined' || !window.speechSynthesis) return;
    const utterance = new window.SpeechSynthesisUtterance(text);
    utterance.lang = 'en-IN';
    utterance.onstart = () => setSpeaking(true);
    utterance.onend = () => setSpeaking(false);
    utterance.onerror = () => setSpeaking(false);
    window.speechSynthesis.speak(utterance);
  }, []);

  // ---- Web Speech API fallback (dev machines only) ---------------------
  const connectWebSpeechFallback = useCallback(() => {
    if (!mountedRef.current) return;
    watchForService();
    if (!OWN_VOICE) speakQueueRef.current.splice(0).forEach(speakInBrowser);
    const RecognitionClass = typeof window !== 'undefined'
      ? (window.SpeechRecognition || window.webkitSpeechRecognition)
      : null;
    if (!RecognitionClass) {
      setIsSupported(false);
      setBackend(null);
      return;
    }
    const recognition = new RecognitionClass();
    recognition.lang = 'en-IN';
    recognition.interimResults = false;
    recognition.maxAlternatives = 1;
    // One listening turn gives one message: results are kept until it ends.
    let heard = null;
    let settle = null;
    recognition.onstart = () => { heard = null; };
    recognition.onresult = (event) => {
      const best = Array.from(event.results, (r) => r[0])
        .reduce((a, b) => (b.transcript.length >= a.transcript.length ? b : a));
      heard = { text: best.transcript, confidence: best.confidence ?? 0 };
      window.clearTimeout(settle);
      settle = window.setTimeout(() => recognition.stop(), SETTLE_MS);
    };
    recognition.onnomatch = () => { heard = heard || { text: '', confidence: 0 }; };
    recognition.onend = () => {
      window.clearTimeout(settle);
      setListening(false);
      const said = heard;
      heard = null;
      if (said) deliver(said.text, said.confidence);
    };
    recognition.onerror = (event) => {
      // Other errors (no permission, no network) are not the visitor's speech.
      if (event.error === 'no-speech') heard = heard || { text: '', confidence: 0 };
    };
    webSpeechRef.current?.abort();
    webSpeechRef.current = recognition;
    setBackend('webspeech');
    setIsSupported(true);
  }, []);

  useEffect(() => {
    mountedRef.current = true;
    connectLocal(false);
    return () => {
      mountedRef.current = false;
      window.clearTimeout(watchTimerRef.current);
      window.clearTimeout(lostTimerRef.current);
      releaseLocal();
      dropSpeech();
      webSpeechRef.current?.abort();
      window.speechSynthesis?.cancel();
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  // Stop talking: the sentence being said and any waiting after it.
  const clearSpeech = useCallback(() => {
    speakQueueRef.current = [];
    if (backend === 'local' && sayingRef.current && wsRef.current?.readyState === WebSocket.OPEN) {
      // sayingRef stays set until punch-speechd answers speaking_finished.
      wsRef.current.send(JSON.stringify({ type: 'stop_speaking' }));
    } else if (backend === 'webspeech') {
      window.speechSynthesis?.cancel();
      setSpeaking(false);
    }
  }, [backend]);

  const start = useCallback(() => {
    if (!isSupported || listening) return;
    clearSpeech(); // tapping the mic while Punch is talking cuts it off
    stoppedRef.current = false;
    if (backend === 'local' && wsRef.current?.readyState === WebSocket.OPEN) {
      wsRef.current.send(JSON.stringify({ type: 'start_listening' }));
      // Optimistic: the server confirms with listening_started, but
      // flipping this immediately keeps the mic button feeling instant on
      // a real network hop instead of waiting a round trip to react.
      setListening(true);
    } else if (backend === 'webspeech' && webSpeechRef.current) {
      setListening(true);
      try {
        webSpeechRef.current.start();
      } catch {
        setListening(false);
      }
    }
  }, [isSupported, listening, backend, clearSpeech]);

  const stop = useCallback(() => {
    stoppedRef.current = true;
    if (backend === 'local' && wsRef.current?.readyState === WebSocket.OPEN) {
      wsRef.current.send(JSON.stringify({ type: 'stop_listening' }));
    } else if (backend === 'webspeech') {
      webSpeechRef.current?.stop();
    }
    setListening(false);
  }, [backend]);

  // Speech/notes.md open question #2: speak only voice-initiated answers,
  // typed Q&A stays silent -- so ChatFrame decides WHEN to call this, this
  // hook only decides HOW.
  // Ask punch-speechd to make the audio before it is needed. background=true
  // for likely answers nobody has asked for yet.
  const prepare = useCallback((raw, { background = false } = {}) => {
    const text = forVoice(raw);
    if (text && localRef.current && wsRef.current?.readyState === WebSocket.OPEN) {
      wsRef.current.send(JSON.stringify({ type: 'prepare', text, background }));
    }
  }, []);

  const speak = useCallback((raw) => {
    const text = forVoice(raw);
    if (!text) return;
    if (backend === 'local' && wsRef.current?.readyState === WebSocket.OPEN) {
      // A sentence that has to wait its turn is made while the one before plays.
      if (sayingRef.current) prepare(raw);
      speakQueueRef.current.push(text);
      sayNext();
    } else if (OWN_VOICE || !backend) {
      // Still connecting, or the voice is still loading: said when it answers.
      queuedAtRef.current = Date.now();
      speakQueueRef.current.push(text);
    } else if (backend === 'webspeech') {
      speakInBrowser(text);
    }
    // else: TTS silently unavailable -- the reply is already on screen
    // (ChatFrame renders it regardless), voice is an enhancement layer only.
  }, [backend, sayNext, prepare, speakInBrowser]);

  return { isSupported, listening, speaking, backend, start, stop, speak, prepare, clearSpeech };
}
