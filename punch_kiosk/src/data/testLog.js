// While testing, every question and answer is written to a file on this laptop
// (punch_kiosk/test_logs/, never in git), so failures can be counted instead of
// screenshotted. Off unless the dev server was started with VITE_TEST_LOG=1.
// The words of a safety or emergency turn are never written down.
const ON = typeof import.meta !== 'undefined' && import.meta.env?.VITE_TEST_LOG === '1';

// recogniser: 'local' is the robot's own (punch-speechd), 'webspeech' the browser's.
export function logTurn({ question, reply, answeredBy, viaVoice, recogniser }) {
  if (!ON) return;
  const sensitive = answeredBy === 'safety' || answeredBy === 'emergency';
  const entry = {
    time: new Date().toISOString(), viaVoice: !!viaVoice, recogniser, answeredBy,
    ...(sensitive ? {} : { question, reply }),
  };
  fetch('/__testlog', { method: 'POST', body: JSON.stringify(entry) }).catch(() => {});
}
