// Run: npm test   (plain node, no extra packages)
import test from 'node:test';
import assert from 'node:assert/strict';
import { createRequire } from 'node:module';
import { getResponse } from '../src/data/chatEngine.js';
import { PLACES } from '../src/data/places.js';

const require = createRequire(import.meta.url);
globalThis.window = {};
require('../Punch_Campus_Map_Kiosk_FULL_UPDATED_v3/map-data.js');
const MAP = globalThis.window.PUNCH_MAP;

test('every chat destination exists on the map', () => {
  for (const p of PLACES) {
    if (p.block) {
      assert.ok(MAP.campus.blocks.some((b) => b.id === p.block), `block ${p.block}`);
    } else {
      const floor = MAP.floors.find((f) => f.id === p.floor);
      assert.ok(floor?.rooms.some((r) => String(r[0]).split('~')[0] === p.room), `${p.floor}: ${p.room}`);
    }
  }
});

const cases = [
  ['how do I get to the AI department', /AI & DS Department/, 'abh-1'],
  ['where is the principal office', /F-01/, 'main-1'],
  ['take me to the placement cell', /F-10/, 'main-1'],
  ['where is the washroom', /F-31.*F-24/s, 'main-1'],
  ['where is the ladies toilet', /F-24/, 'main-1'],
  ['where is the canteen', /Canteen/, undefined],
  ['auditorium evide', /Auditorium/, 'main-2'],
  ['how do I get to the college', /Mattoor/],
  ['what are the library hours', /8:00 PM/],
  ['where is the library', /not marked on my map/],
  ['what is the fee for btech cse', /fee/i],
  ['who is the principal', /Murali/],
  ['who is the hod of cse', /Head of the Computer Science/],
  ['i want to complain', /Grievance/],
  ['where are the college buses', /30 college buses/],
  ['how are you', /doing well/],
  ['who made you', /students/],
];

for (const q of ['what is the fee for btech cse', 'how much is the hostel fee', 'mess charges', 'how much does management quota ece cost', 'mca fees']) {
  test(`fees go to the office: ${q}`, () => {
    const out = getResponse(q);
    assert.equal(out.rule, 'fees');
    assert.match(out.reply, /contact the college office/);
    assert.doesNotMatch(out.reply, /₹|\bRs\b/);
  });
}

for (const [question, expected, floor] of cases) {
  test(question, () => {
    const out = getResponse(question);
    assert.ok(out.matched, `no rule matched: ${question}`);
    assert.match(out.reply, expected);
    if (floor) assert.equal(out.action?.floor, floor);
  });
}

test('questions that are not about directions do not offer the map', () => {
  for (const q of ['how to get placement', 'show me placement statistics', 'find out about civil engineering admissions', 'where is the ground floor']) {
    assert.notEqual(getResponse(q).action?.type, 'map', q);
  }
});

test('a question with no answer still falls back', () => {
  assert.equal(getResponse('what is the meaning of life').matched, false);
});

test('a ragging report gets the helpline numbers', () => {
  const r = getResponse('I want to report ragging');
  assert.match(r.text || r.reply, /1800-180-5522/);
});
