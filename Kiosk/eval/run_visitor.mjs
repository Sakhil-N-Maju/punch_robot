// Puts the visitor questions through the kiosk's rules (no model needed).
//   node run_visitor.mjs visitor_dev.tsv [--all]
import fs from 'node:fs';
import { getResponse, createChatContext } from '../../punch_kiosk/src/data/chatEngine.js';

const rows = fs.readFileSync(process.argv[2], 'utf8').split(/\r?\n/).filter((l) => l && !l.startsWith('#')).map((l) => l.split('\t'));
let right = 0;
for (const [question, expected] of rows) {
  const { reply, matched, rule } = getResponse(question, createChatContext());
  const ok = expected === 'MODEL' ? !matched : matched && new RegExp(expected, 's').test(reply);
  right += ok;
  if (!ok || process.argv.includes('--all')) console.log(`${ok ? 'ok  ' : 'MISS'} ${question} | ${rule ?? '-'} | ${reply}`);
}
console.log(`${right}/${rows.length} right`);
