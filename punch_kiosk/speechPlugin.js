/**
 * Starts the robot's speech service (../Speech/speechd.py) along with
 * `npm run dev`, so the kiosk has its own voice and recogniser without a
 * second terminal. Needs the models in PUNCH_MODELS (default: punch_models in
 * your home folder); Speech/start_voice_test.bat sets those up the first time.
 * PUNCH_SPEECH=0 turns this off.
 */
import { spawn } from 'node:child_process';
import fs from 'node:fs';
import net from 'node:net';
import os from 'node:os';
import path from 'node:path';

const PORT = 8765;

// True if nothing is listening there yet (the .bat may have started it).
const portFree = () => new Promise((resolve) => {
  const probe = net.createServer();
  probe.once('error', () => resolve(false));
  probe.listen(PORT, '127.0.0.1', () => probe.close(() => resolve(true)));
});

function settings() {
  const home = os.homedir();
  const models = process.env.PUNCH_MODELS || path.join(home, 'punch_models');
  const parakeet = path.join(models, 'sherpa-onnx-nemo-parakeet-tdt-0.6b-v3-int8');
  const goonj = path.join(models, 'goonj-1-82M');
  const kokoro = path.join(models, 'kokoro-en-v0_19');
  const hasGoonj = fs.existsSync(path.join(goonj, 'goonj.onnx'));
  const ready = fs.existsSync(path.join(parakeet, 'encoder.int8.onnx'))
    && (hasGoonj || fs.existsSync(path.join(kokoro, 'model.onnx')));
  const conda = path.join(home, 'miniconda3', 'python.exe');
  const python = process.env.PUNCH_PYTHON
    || (fs.existsSync(conda) ? conda : process.platform === 'win32' ? 'python' : 'python3');
  const env = {
    PYTHONUTF8: '1',
    PYTHONUNBUFFERED: '1',
    SPEECH_STT_BACKEND: 'parakeet',
    SPEECH_PARAKEET_DIR: parakeet,
    SPEECH_TTS_BACKEND: hasGoonj ? 'goonj' : 'kokoro',
    SPEECH_GOONJ_DIR: goonj,
    SPEECH_KOKORO_DIR: kokoro,
    SPEECH_TTS_CACHE_DIR: path.join(models, 'tts_cache'),
    // A laptop with 8 or more cores makes the voice sooner on 8 threads.
    SPEECH_NUM_THREADS: os.cpus().length >= 16 ? '8' : '4',
    ...process.env, // anything already set wins
  };
  return { models, ready, python, env };
}

async function start(speechDir, logger) {
  // One per dev-server process: Vite restarts must not start another.
  if (process.env.PUNCH_SPEECH === '0' || globalThis.punchSpeech) return;
  if (!(await portFree())) {
    logger.info(`Punch voice: something is already on port ${PORT}, using it.`);
    return;
  }
  const { models, ready, python, env } = settings();
  if (!ready) {
    logger.warn(`Punch voice not started: models missing in ${models}. `
      + "Run Speech/start_voice_test.bat once. Until then the page uses the browser's voice.");
    return;
  }
  logger.info('Punch voice: loading. Ready when "punch-speechd listening" appears.');
  const child = spawn(python, ['speechd.py'], { cwd: speechDir, env, stdio: 'inherit' });
  globalThis.punchSpeech = child;
  const stop = () => child.kill();
  process.once('exit', stop);
  child.on('error', (err) => logger.error(`Punch voice could not start: ${err.message}`));
  child.on('close', (code) => {
    if (code) logger.error(`Punch voice stopped (code ${code}). See the message above.`);
    process.removeListener('exit', stop);
    globalThis.punchSpeech = null;
  });
}

export function speechPlugin(speechDir) {
  return {
    name: 'punch-speech',
    apply: 'serve',
    config() {
      // Tells the page to wait for this voice and not use the browser's.
      if (process.env.PUNCH_SPEECH !== '0' && settings().ready) process.env.VITE_PUNCH_SPEECH ??= '1';
    },
    configureServer(server) {
      server.httpServer?.once('listening', () => start(speechDir, server.config.logger));
    },
  };
}
