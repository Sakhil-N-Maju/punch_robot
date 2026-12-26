import { useCallback, useEffect, useRef, useState } from 'react';

// punch-speechd (Speech/speechd.py) listens here -- see Speech/protocol.py
// for the wire format both sides implement. Localhost only: this bridge is
// never meant to leave the robot, see Speech/notes.md "Interaction model".
const SPEECHD_URL =
  import.meta.env?.VITE_SPEECHD_URL || 'ws://localhost:8765';
const HELLO_TIMEOUT_MS = 1500; // give the local service this long to prove it's real before falling back
const RECONNECT_DELAYS_MS = [2000, 4000, 8000, 8000]; // last value repeats -- see notes.md "Mid-session drop"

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
export function useSpeechRecognition({ onResult } = {}) {
  const [isSupported, setIsSupported] = useState(false);
  const [listening, setListening] = useState(false);
  const [speaking, setSpeaking] = useState(false);
  const [backend, setBackend] = useState(null); // 'local' | 'webspeech' | null

  const onResultRef = useRef(onResult);
  useEffect(() => { onResultRef.current = onResult; });

  const wsRef = useRef(null);
  const webSpeechRef = useRef(null);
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
  const connectLocal = useCallback((isReconnect) => {
    let settledInitialAttempt = false;
    const ws = new WebSocket(SPEECHD_URL);
    wsRef.current = ws;

    const helloTimer = isReconnect ? null : window.setTimeout(() => {
      if (!settledInitialAttempt) {
        settledInitialAttempt = true;
        ws.close();
        connectWebSpeechFallback();
      }
    }, HELLO_TIMEOUT_MS);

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
          if (mountedRef.current) {
            setBackend('local');
            setIsSupported(true);
          }
          break;
        case 'listening_started':
          setListening(true);
          break;
        case 'listening_stopped':
          setListening(false);
          break;
        case 'transcript':
          if (msg.text) onResultRef.current && onResultRef.current(msg.text);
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

    ws.onclose = () => {
      if (helloTimer) window.clearTimeout(helloTimer);
      setListening(false);
      dropSpeech();
      if (!settledInitialAttempt) {
        // Never got a hello at all -- treat like a failed initial connect.
        settledInitialAttempt = true;
        connectWebSpeechFallback();
        return;
      }
      // Was working, then dropped mid-session (service crash/restart,
      // Speech/notes.md "Mid-session drop"). Flip to unsupported live so
      // the mic button disappears instead of sitting there dead, and try
      // to reconnect -- systemd's Restart=always should bring the real
      // service back.
      if (mountedRef.current) {
        setIsSupported(false);
        setBackend(null);
      }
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

  // ---- Web Speech API fallback (dev machines only) ---------------------
  const connectWebSpeechFallback = useCallback(() => {
    if (!mountedRef.current) return;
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
    recognition.onresult = (event) => {
      const transcript = event.results[0]?.[0]?.transcript ?? '';
      onResultRef.current && onResultRef.current(transcript);
    };
    recognition.onend = () => setListening(false);
    recognition.onerror = () => setListening(false);
    webSpeechRef.current = recognition;
    setBackend('webspeech');
    setIsSupported(true);
  }, []);

  useEffect(() => {
    mountedRef.current = true;
    connectLocal(false);
    return () => {
      mountedRef.current = false;
      if (reconnectTimerRef.current) window.clearTimeout(reconnectTimerRef.current);
      wsRef.current?.close();
      webSpeechRef.current?.abort();
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const start = useCallback(() => {
    if (!isSupported || listening) return;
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
  }, [isSupported, listening, backend]);

  const stop = useCallback(() => {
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
  const speak = useCallback((raw) => {
    // Symbols a voice reads badly (arrows in menu paths).
    const text = raw.replace(/\s*→\s*/g, ', then ');
    if (!text) return;
    if (backend === 'local' && wsRef.current?.readyState === WebSocket.OPEN) {
      speakQueueRef.current.push(text);
      sayNext();
    } else if (backend === 'webspeech' && typeof window !== 'undefined' && window.speechSynthesis) {
      // Best-effort dev-machine convenience, not the real TTS path -- see
      // Speech/notes.md "Language / accent limitations" for why Piper (not
      // this) is what actually ships.
      const utterance = new window.SpeechSynthesisUtterance(text);
      utterance.lang = 'en-IN';
      utterance.onstart = () => setSpeaking(true);
      utterance.onend = () => setSpeaking(false);
      utterance.onerror = () => setSpeaking(false);
      window.speechSynthesis.speak(utterance);
    }
    // else: TTS silently unavailable -- the reply is already on screen
    // (ChatFrame renders it regardless), voice is an enhancement layer only.
  }, [backend, sayNext]);

  // Forget sentences not yet started (the visitor has asked something else).
  const clearSpeech = useCallback(() => {
    speakQueueRef.current = [];
    if (backend === 'webspeech') window.speechSynthesis?.cancel();
  }, [backend]);

  return { isSupported, listening, speaking, backend, start, stop, speak, clearSpeech };
}
