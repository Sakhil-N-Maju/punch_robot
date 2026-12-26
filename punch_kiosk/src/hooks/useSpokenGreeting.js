import { useEffect, useRef } from 'react';
import { greetingSentence } from './greetingSentence.js';

const SPEECHD_URL = import.meta.env?.VITE_SPEECHD_URL || 'ws://localhost:8765';
const MIN_GAP_MS = 30000; // a busy hall must not turn into a stream of hellos
const GIVE_UP_MS = 20000;

/**
 * Says hello out loud when greetingd reports a visitor. Opens punch-speechd
 * only for that sentence: the service serves one connection at a time, and
 * the chat screen needs it the rest of the time. Silent if it isn't running.
 */
export function useSpokenGreeting(greeting, enabled) {
  const lastRef = useRef(0);
  const wsRef = useRef(null);

  useEffect(() => {
    if (!enabled || !greeting || Date.now() - lastRef.current < MIN_GAP_MS) return;
    lastRef.current = Date.now();
    const ws = new WebSocket(SPEECHD_URL);
    wsRef.current = ws;
    const timer = window.setTimeout(() => ws.close(), GIVE_UP_MS);
    ws.onmessage = (event) => {
      let msg;
      try { msg = JSON.parse(event.data); } catch { return; }
      if (msg.type === 'hello' && msg.service === 'punch-speechd') {
        ws.send(JSON.stringify({ type: 'speak', text: greetingSentence(greeting) }));
      } else if (msg.type === 'speaking_finished' || msg.type === 'error') {
        window.clearTimeout(timer);
        ws.close();
      }
    };
  }, [greeting, enabled]);

  // Leaving the home screen hands the connection over to the chat.
  useEffect(() => { if (!enabled) wsRef.current?.close(); }, [enabled]);
}
