/**
 * Starts the chatbot service (../Kiosk/ragd/, port 8767) along with
 * `npm run dev`. It answers what the kiosk's fixed rules do not, by searching
 * the college's facts and letting a local model in Ollama word the reply.
 * Without Ollama or the model the kiosk still runs, on its rules alone; run
 * Kiosk/ragd/run_local_test.bat once to install them. PUNCH_CHAT=0 turns this off.
 */
import { spawn } from 'node:child_process';
import fs from 'node:fs';
import net from 'node:net';
import os from 'node:os';
import path from 'node:path';

const PORT = 8767;
const KEEP_LOADED_MS = 4 * 60 * 1000; // Ollama unloads an idle model after 5 minutes

const portFree = () => new Promise((resolve) => {
  const probe = net.createServer();
  probe.once('error', () => resolve(false));
  probe.listen(PORT, '127.0.0.1', () => probe.close(() => resolve(true)));
});
const wait = (ms) => new Promise((resolve) => { setTimeout(resolve, ms); });

const models = async (server) => {
  try {
    const reply = await fetch(`${server}/api/tags`, { signal: AbortSignal.timeout(2000) });
    return (await reply.json()).models.map((m) => m.name);
  } catch {
    return null; // not running
  }
};

function run(command, args, options) {
  return new Promise((resolve) => {
    const child = spawn(command, args, options);
    child.on('error', () => resolve(-1));
    child.on('close', resolve);
  });
}

async function start(dir, logger) {
  if (process.env.PUNCH_CHAT === '0' || globalThis.punchChat) return;
  globalThis.punchChat = true;
  if (!(await portFree())) {
    logger.info(`Punch chatbot: something is already on port ${PORT}, using it.`);
    return;
  }
  const conda = path.join(os.homedir(), 'miniconda3', 'python.exe');
  const python = process.env.PUNCH_PYTHON
    || (fs.existsSync(conda) ? conda : process.platform === 'win32' ? 'python' : 'python3');
  const env = {
    PYTHONUTF8: '1', PYTHONUNBUFFERED: '1', RAG_LLM_ENABLED: '1', ...process.env,
  };

  const providers = path.join(dir, 'providers.json');
  if (!fs.existsSync(providers)) fs.copyFileSync(path.join(dir, 'providers.local.example.json'), providers);
  // Only a model on this computer needs starting; cloud ones are left alone.
  const local = JSON.parse(fs.readFileSync(providers, 'utf8')).find((p) => /127\.0\.0\.1:11434|localhost:11434/.test(p.base_url));
  if (local) {
    const server = local.base_url.replace(/\/v1\/?$/, '');
    let have = await models(server);
    if (!have) {
      const installed = path.join(process.env.LOCALAPPDATA || '', 'Programs', 'Ollama', 'ollama.exe');
      const ollama = spawn(fs.existsSync(installed) ? installed : 'ollama', ['serve'], { stdio: 'ignore', windowsHide: true });
      ollama.on('error', () => {});
      process.once('exit', () => ollama.kill());
      for (let i = 0; i < 20 && !have; i += 1) {
        await wait(1000);
        have = await models(server);
      }
    }
    if (!have || !have.includes(local.model)) {
      logger.warn(`Punch chatbot: ${have ? `the model ${local.model} is not in Ollama` : 'Ollama is not running'}. `
        + 'Only the fixed answers will work. Run Kiosk/ragd/run_local_test.bat once.');
      return;
    }
    // Load the model now, not at the first visitor's question, and keep it loaded.
    const load = () => fetch(`${server}/api/generate`, {
      method: 'POST', body: JSON.stringify({ model: local.model, keep_alive: '10m' }),
    }).catch(() => {});
    load();
    setInterval(load, KEEP_LOADED_MS).unref();
  }

  const built = await run(python, ['tools/build_index.py', '--if-changed'], { cwd: dir, env, stdio: ['ignore', 'ignore', 'inherit'] });
  if (built !== 0) {
    logger.error('Punch chatbot: the facts could not be prepared. See the message above.');
    return;
  }
  const child = spawn(python, ['ragd.py'], { cwd: dir, env, stdio: 'inherit' });
  const stop = () => child.kill();
  process.once('exit', stop);
  child.on('error', (err) => logger.error(`Punch chatbot could not start: ${err.message}`));
  child.on('close', (code) => {
    if (code) logger.error(`Punch chatbot stopped (code ${code}). See the message above.`);
    process.removeListener('exit', stop);
    globalThis.punchChat = null;
  });
}

export function chatPlugin(dir) {
  return {
    name: 'punch-chat',
    apply: 'serve',
    config() {
      // The page only looks for the chatbot when it is given this address.
      if (process.env.PUNCH_CHAT !== '0') process.env.VITE_RAG_WS_URL ??= `ws://127.0.0.1:${PORT}`;
    },
    configureServer(server) {
      server.httpServer?.once('listening', () => start(dir, server.config.logger)
        .catch((err) => server.config.logger.error(`Punch chatbot: ${err.message}`)));
    },
  };
}
