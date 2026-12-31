import { useEffect, useRef, useState } from 'react';

// Kiosk/greetingd (Kiosk/greetingd/greetingd.py) listens here -- see
// Kiosk/greetingd/protocol.py for the wire format both sides implement.
// Localhost only, same posture as Speech's SPEECHD_URL in
// useSpeechRecognition.js: this bridge is never meant to leave the robot.
const GREETINGD_URL =
  import.meta.env?.VITE_GREETINGD_URL || 'ws://127.0.0.1:8766';
const HELLO_TIMEOUT_MS = 1500; // give the local service this long to prove it's real
const RECONNECT_DELAYS_MS = [2000, 4000, 8000, 8000]; // last value repeats
// How long a "greet" event stays reflected in `greeting` before this hook
// clears it back to null on its own. Kiosk/greetingd never sends an
// "un-greet" -- it fires once per visitor and stops -- so *something* has
// to time the banner back out; doing it here (not in Greeting.jsx) keeps
// that policy in one place regardless of which component ends up
// rendering it.
const GREETING_VISIBLE_MS = 10000;

/**
 * useFaceGreeting — camera-presence + personalised-greeting feed for the
 * kiosk Home screen, bridged from Emotion/'s face signal via
 * Kiosk/greetingd (see that folder's README for the full design).
 *
 * Unlike useSpeechRecognition.js, there is no fallback backend to settle
 * on -- this is a pure enhancement layer with nothing to degrade to but
 * "off" (Kiosk/greetingd/README.md "Design decisions"). So this hook
 * deliberately keeps retrying with the same capped backoff
 * (RECONNECT_DELAYS_MS) whether the very first connection attempt fails
 * (service not installed / not started yet) or a later one drops
 * mid-session (service restart) -- useSpeechRecognition.js only retries
 * the second case, because its first case has a real fallback
 * (Web Speech API) to settle on instead of polling forever. Retrying
 * forever here means a kiosk that boots before greetingd finishes starting
 * (or before it's installed at all, on a dev machine) picks it up
 * automatically the moment it's up, at the cost of one cheap WebSocket
 * connect attempt every 8s in the steady state.
 *
 * Returns:
 *   connected     -- true once the hello handshake confirms a real
 *                     punch-greetingd on the other end.
 *   analyzing     -- Emotion/'s camera-active flag (see Emotion/README.md:
 *                     "so the kiosk UI can show a camera-active indicator").
 *   faceDetected  -- whether anyone is in frame right now.
 *   greeting      -- {status: 'known'|'anonymous', name: string|null} for
 *                     GREETING_VISIBLE_MS after each debounced visitor
 *                     greet, else null. Kiosk/greetingd already debounces
 *                     per visitor server-side (Kiosk/greetingd/
 *                     face_client.py) -- this hook just renders whatever it
 *                     is told, once, and times the banner back out.
 */
export function useFaceGreeting() {
  const [connected, setConnected] = useState(false);
  const [analyzing, setAnalyzing] = useState(false);
  const [faceDetected, setFaceDetected] = useState(false);
  const [greeting, setGreeting] = useState(null);

  const wsRef = useRef(null);
  const reconnectAttemptRef = useRef(0);
  const reconnectTimerRef = useRef(null);
  const greetingTimerRef = useRef(null);
  const mountedRef = useRef(true);

  useEffect(() => {
    mountedRef.current = true;

    const connect = (isReconnect) => {
      let settledInitialAttempt = false;
      const ws = new WebSocket(GREETINGD_URL);
      wsRef.current = ws;

      const helloTimer = isReconnect ? null : window.setTimeout(() => {
        if (!settledInitialAttempt) {
          settledInitialAttempt = true;
          ws.close();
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
            if (msg.service !== 'punch-greetingd') return; // not our service -- let the timeout fall through
            if (helloTimer) window.clearTimeout(helloTimer);
            settledInitialAttempt = true;
            reconnectAttemptRef.current = 0;
            if (mountedRef.current) setConnected(true);
            break;
          case 'presence':
            if (mountedRef.current) {
              setAnalyzing(!!msg.analyzing);
              setFaceDetected(!!msg.face_detected);
            }
            break;
          case 'greet':
            if (mountedRef.current) {
              setGreeting({ status: msg.status, name: msg.name });
              if (greetingTimerRef.current) window.clearTimeout(greetingTimerRef.current);
              greetingTimerRef.current = window.setTimeout(() => {
                if (mountedRef.current) setGreeting(null);
              }, GREETING_VISIBLE_MS);
            }
            break;
          default:
            break; // e.g. "error" -- reserved, nothing sends it yet (protocol.py)
        }
      };

      ws.onclose = () => {
        if (helloTimer) window.clearTimeout(helloTimer);
        if (mountedRef.current) {
          setConnected(false);
          setAnalyzing(false);
          setFaceDetected(false);
          // Deliberately NOT clearing `greeting` here -- a visitor already
          // greeted stays greeted on screen for its normal
          // GREETING_VISIBLE_MS even if the bridge drops mid-banner; a
          // reconnect blip shouldn't yank a name off the screen mid-read.
        }
        settledInitialAttempt = true;
        const delay = RECONNECT_DELAYS_MS[Math.min(reconnectAttemptRef.current, RECONNECT_DELAYS_MS.length - 1)];
        reconnectAttemptRef.current += 1;
        reconnectTimerRef.current = window.setTimeout(() => {
          if (mountedRef.current) connect(true);
        }, delay);
      };

      ws.onerror = () => {
        // onclose always follows onerror for a WebSocket -- no separate
        // handling needed, this just stops it being an "unhandled" event.
      };
    };

    connect(false);

    return () => {
      mountedRef.current = false;
      if (reconnectTimerRef.current) window.clearTimeout(reconnectTimerRef.current);
      if (greetingTimerRef.current) window.clearTimeout(greetingTimerRef.current);
      wsRef.current?.close();
    };
  }, []);

  return { connected, analyzing, faceDetected, greeting };
}
