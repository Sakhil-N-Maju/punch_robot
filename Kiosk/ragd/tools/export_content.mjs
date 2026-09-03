// Dump punch-kiosk/src/data/asietContent.js to JSON on stdout.
//
//     node tools/export_content.mjs /abs/path/to/asietContent.js
//
// Why this exists: asietContent.js is an ES module, and it is the single
// source of truth for kiosk content (see its own header). Re-parsing JS from
// Python -- with a regex, or by maintaining a second hand-written copy of the
// same facts -- is how the retrieval index quietly ends up disagreeing with
// what the detail panels on screen actually say. Letting node do the import
// makes that class of drift impossible: if it isn't exported from the content
// module, it can't get into the index.
//
// Functions are skipped. `getCarouselSlides` is the only one today; it is a
// live date filter over `events`, and ingest.py indexes the raw `events`
// array instead so a rebuilt index isn't silently pinned to the date it was
// built on.
//
// Exit codes: 0 with JSON on stdout, 1 with a message on stderr. ingest.py
// surfaces stderr verbatim rather than falling back to a guess.

import { pathToFileURL } from "node:url";

const path = process.argv[2];
if (!path) {
  process.stderr.write("usage: node export_content.mjs <path-to-asietContent.js>\n");
  process.exit(1);
}

let mod;
try {
  mod = await import(pathToFileURL(path).href);
} catch (err) {
  process.stderr.write(`failed to import ${path}: ${err && err.message}\n`);
  process.exit(1);
}

const out = {};
for (const [key, value] of Object.entries(mod)) {
  if (typeof value === "function") continue;
  if (key === "default") continue;
  out[key] = value;
}

process.stdout.write(JSON.stringify(out));
