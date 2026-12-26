// ragClient — the kiosk's connection to punch-ragd, the retrieval-grounded
// fallback service (Kiosk/ragd/).
//
// This sits BEHIND chatEngine.js, never in front of it. The rule engine
// answers first and its answers are unchanged; this client is consulted only
// when a question matched no rule — the case that used to go straight to the
// fallback sentence. That ordering is the whole design (see
// Architecture/ARCHITECTURE.md §5): the rules are fast and provably correct,
// so nothing that a rule can answer should ever reach a language model.
//
// Disabled unless VITE_RAG_WS_URL is set at build time. A kiosk built without
// it behaves exactly as it did before this file existed — no socket, no
// timers, no behaviour change. That is deliberate: the service is expected to
// be absent far more often than present while the board question in
// ARCHITECTURE.md §8 item 11 is still open.
//
// Failure is always silent and always falls back. A visitor must never see a
// connection error, a spinner that never resolves, or a different-sounding
// "something went wrong" reply — punch-ragd's own refusals already come back
// as the same fallback sentence chatEngine.js uses, so a failure here and a
// refusal there are indistinguishable on screen, by design.

const URL_FROM_ENV =
  (typeof import.meta !== 'undefined' && import.meta.env
    && import.meta.env.VITE_RAG_WS_URL) || null;

// A visitor is standing at the screen. Past this, the fallback sentence is
// kinder than more waiting — and punch-ragd has its own, shorter model
// timeout, so hitting this one usually means the service is wedged, not slow.
const ASK_TIMEOUT_MS = 15000;
const RECONNECT_MS = 5000;

export function isRagEnabled() {
  return Boolean(URL_FROM_ENV);
}

export function createRagClient({ url = URL_FROM_ENV } = {}) {
  if (!url) return null;

  let socket = null;
  let ready = false;          // socket open AND punch-ragd said ready
  let closed = false;         // close() was called; stop reconnecting
  let reconnectTimer = null;
  let nextId = 1;
  const pending = new Map();  // id -> { resolve, timer }

  function arm(id) {
    // Restarted by every streamed sentence: the limit is on silence.
    return window.setTimeout(() => {
      settle(id, null);
    }, ASK_TIMEOUT_MS);
  }

  function settle(id, value) {
    const entry = pending.get(id);
    if (!entry) return;        // already timed out, or a late duplicate
    window.clearTimeout(entry.timer);
    pending.delete(id);
    entry.resolve(value);
  }

  function failAllPending() {
    for (const id of Array.from(pending.keys())) settle(id, null);
  }

  function scheduleReconnect() {
    if (closed || reconnectTimer) return;
    reconnectTimer = window.setTimeout(() => {
      reconnectTimer = null;
      connect();
    }, RECONNECT_MS);
  }

  function connect() {
    if (closed) return;
    try {
      socket = new WebSocket(url);
    } catch {
      scheduleReconnect();
      return;
    }

    socket.onopen = () => { /* not ready until the hello frame says so */ };

    socket.onmessage = (event) => {
      let msg;
      try {
        msg = JSON.parse(event.data);
      } catch {
        return;
      }
      if (msg.type === 'hello') {
        // `ready` false means punch-ragd is up but has no index. Treat it as
        // unavailable rather than asking it questions it can only refuse.
        ready = msg.service === 'punch-ragd' && msg.ready === true;
        return;
      }
      if (msg.type === 'chunk') {
        const entry = pending.get(msg.id);
        if (entry && typeof msg.text === 'string') {
          window.clearTimeout(entry.timer);
          entry.timer = arm(msg.id);
          entry.onChunk?.(msg.text);
        }
        return;
      }
      if (msg.type === 'answer') {
        settle(msg.id, {
          reply: typeof msg.reply === 'string' ? msg.reply : '',
          grounded: msg.grounded === true,
          sources: Array.isArray(msg.sources) ? msg.sources : [],
        });
        return;
      }
      if (msg.type === 'error') settle(msg.id, null);
    };

    socket.onclose = () => {
      ready = false;
      failAllPending();
      scheduleReconnect();
    };

    // onerror is followed by onclose in every browser; reconnect is handled
    // there so it does not get scheduled twice.
    socket.onerror = () => { ready = false; };
  }

  connect();

  return {
    get available() {
      return ready && socket && socket.readyState === WebSocket.OPEN;
    },

    // Resolves with { reply, grounded, sources } or null. Never rejects:
    // every caller of this is on the path to showing a visitor something, and
    // an unhandled rejection there is a blank chat bubble.
    //
    // `history` is the recent conversation, [{ role: 'user'|'assistant', text }].
    // `onChunk` receives each checked sentence while the answer is being
    // written; the resolved reply is the whole answer.
    ask(query, { history = [], onChunk } = {}) {
      if (!this.available) return Promise.resolve(null);
      const id = String(nextId++);
      return new Promise((resolve) => {
        pending.set(id, { resolve, onChunk, timer: arm(id) });
        try {
          socket.send(JSON.stringify({
            type: 'ask', id, query, history, stream: Boolean(onChunk),
          }));
        } catch {
          settle(id, null);
        }
      });
    },

    close() {
      closed = true;
      if (reconnectTimer) window.clearTimeout(reconnectTimer);
      failAllPending();
      if (socket) socket.close();
    },
  };
}
