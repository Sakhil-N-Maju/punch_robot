import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const MAP_SRC_DIR = path.resolve(__dirname, 'Punch_Campus_Map_Kiosk_FULL_UPDATED_v3');
const MAP_RUNTIME_FILES = [
  'index.html',
  'styles.css',
  'app.js',
  'map-data.js',
  'map3d.js',
  'nav.js',
  'vendor/three.min.js',
  'vendor/THREE-LICENSE.txt',
];
const MIME_TYPES = {
  '.html': 'text/html; charset=utf-8',
  '.css': 'text/css; charset=utf-8',
  '.js': 'application/javascript; charset=utf-8',
  '.txt': 'text/plain; charset=utf-8',
};

/**
 * Serves Punch_Campus_Map_Kiosk_FULL_UPDATED_v3 at /campus-map/ in dev and
 * copies only its runtime assets into dist/campus-map/ on build, keeping
 * that folder as the single source of truth without duplicating files.
 */
function campusMapPlugin() {
  const allowed = new Set(MAP_RUNTIME_FILES);
  return {
    name: 'punch-campus-map',
    configureServer(server) {
      server.middlewares.use('/campus-map', (req, res, next) => {
        const rawPath = (req.url || '/').split('?')[0].replace(/^\/+/, '');
        const relPath = rawPath === '' ? 'index.html' : rawPath;
        if (!allowed.has(relPath)) return next();
        const filePath = path.join(MAP_SRC_DIR, relPath);
        if (!fs.existsSync(filePath)) return next();
        const ext = path.extname(relPath);
        res.setHeader('Content-Type', MIME_TYPES[ext] || 'application/octet-stream');
        fs.createReadStream(filePath).pipe(res);
      });
    },
    writeBundle(options) {
      const outRoot = options.dir
        ? path.resolve(options.dir, 'campus-map')
        : path.resolve(__dirname, 'dist', 'campus-map');
      for (const relPath of MAP_RUNTIME_FILES) {
        const src = path.join(MAP_SRC_DIR, relPath);
        const dest = path.join(outRoot, relPath);
        if (!fs.existsSync(src)) continue;
        fs.mkdirSync(path.dirname(dest), { recursive: true });
        fs.copyFileSync(src, dest);
      }
    },
  };
}

export default defineConfig({
  plugins: [react(), campusMapPlugin()],
  server: {
    host: true,
    port: 5173,
  },
});
