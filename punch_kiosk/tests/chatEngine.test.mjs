// Run: npm test   (plain node, no extra packages)
import test from 'node:test';
import assert from 'node:assert/strict';
import { departmentWork, workOf } from '../src/data/departmentWork.js';
import { existsSync, readFileSync } from 'node:fs';
import { createRequire } from 'node:module';
import { getResponse } from '../src/data/chatEngine.js';
import { PLACES } from '../src/data/places.js';
import { isUnclear } from '../src/data/heard.js';
import { OFFERED_QUESTIONS } from '../src/data/didYouMean.js';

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
  ['who is the principal', /Murali is our Principal\.$/],
  ['who is the ceo', /^Dr\. Ramaswamy M is our Chief Executive Officer \(CEO\)\.$/],
  ['who is your coo', /Sankar Subramaniam/],
  ['who is the chief financial officer', /Srinivas M A/],
  ['who is the senior associate director', /Jacob George C/],
  ['who runs the college', /Anand.*Ramaswamy.*Subramaniam.*Srinivas.*Jacob George.*Murali.*Rajaraman/s],
  ['who is the hod of cse', /heads our Computer Science/],
  ['i want to complain', /Grievance/],
  ['where are the college buses', /30 college buses/],
  ['how are you', /doing well/],
  ['who made you', /students/],
];

for (const q of ['what is the fee for btech cse', 'how much is the hostel fee', 'mess charges', 'how much does management quota ece cost', 'mca fees']) {
  test(`fees go to the office: ${q}`, () => {
    const out = getResponse(q);
    assert.equal(out.rule, 'fees');
    assert.match(out.reply, /contact our college office/);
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

test('"person in charge" of a department is not a fee question', () => {
  for (const q of ['i need to meet the person in charge of the CSE department', 'who is in-charge of the hostel']) {
    assert.notEqual(getResponse(q).rule, 'fees', q);
  }
  assert.equal(getResponse('what are the hostel charges').rule, 'fees');
  assert.equal(getResponse('i need to meet the person in charge of the CSE department').rule, 'hod');
});

test('someone needing help gets the emergency reply', () => {
  for (const q of ['medical emergency', 'emergency', 'help, it is an emergency', 'someone collapsed', 'my friend is having a seizure',
    'i need a doctor', 'call an ambulance', 'my friend fainted please help', 'someone is very sick', "i'm not feeling well",
    'she is bleeding', 'there is a fire in the lab', 'is there a doctor here', 'my friend passed out', 'he cannot breathe']) {
    assert.equal(getResponse(q).rule, 'emergency', q);
  }
});

test('ordinary questions with similar words are not emergencies', () => {
  for (const q of ['where is the emergency exit', 'what was the pass out year of the first batch', 'i want to be a doctor',
    'is there a doctorate programme', 'do you teach fire and safety', 'what are bleeding edge technologies',
    'i am not well versed in coding', 'is there a doctor on campus?', 'tell me about biomedical engineering']) {
    assert.notEqual(getResponse(q).rule, 'emergency', q);
  }
  assert.equal(getResponse('ragging emergency helpline').rule, 'anti-ragging');
});

test('questions heard from the first recorded speakers', () => {
  assert.equal(getResponse('i want to borrow a semester one physics textbook. where can i find it? also show me the way').rule, 'library');
  const heard = getResponse("i need to meet the person in charge of the c department");
  assert.match(heard.reply, /Computer Science/);
  assert.match(getResponse('who is the person in charge of the department').reply, /Which department/);
});

test('unclear speech is asked again, clear speech is answered', () => {
  for (const t of ['', '   ', 'uh', 'um hmm', 'the', 'uh, the.']) assert.equal(isUnclear(t), true, t);
  for (const t of ['fees', 'library', 'where is the canteen', 'uh who is the principal']) assert.equal(isUnclear(t), false, t);
  assert.equal(isUnclear('where is the canteen', 0.2), true);
  assert.equal(isUnclear('where is the canteen', 0.9), false);
  assert.equal(isUnclear('someone collapsed', 0.2), false);
});

test('half a question is asked again; a fainting student is an emergency', () => {
  for (const q of ['What', 'What are', 'What are the', 'who is']) assert.equal(isUnclear(q), true, q);
  for (const q of ['What are the fees', 'who are you', 'how are you']) assert.equal(isUnclear(q), false, q);
  assert.equal(getResponse('Some students faint').rule, 'emergency');
});

test('plural emergencies and "authority of a department" reach the right rule', () => {
  assert.equal(getResponse('Who to approach during medical emergencies').rule, 'emergency');
  assert.equal(getResponse('Which person in the college should I contact for the medical emergencies').rule, 'emergency');
  const hod = getResponse('Who is the authority of artificial intelligence and data science Department of the college');
  assert.equal(hod.rule, 'hod');
  assert.match(hod.reply, /Amrutha/);
});

test('follow-ups name HoDs from the directory, never the model', () => {
  let ctx = getResponse('who is the head of the department of computer science and engineering').context;
  for (const [q, names] of [
    ['then what about the mechanical department', ['Jithesh']],
    ['what about electronics department', ['Neema']],
    ['i also want to know electrical as well as artificial intelligence', ['Sreena', 'Amrutha']],
  ]) {
    const r = getResponse(q, ctx);
    assert.equal(r.rule, 'hod', q);
    for (const name of names) assert.ok(r.reply.includes(name), `${q}: ${r.reply}`);
    ctx = r.context;
  }
  assert.ok(!getResponse('who is the hod of electrical and electronics').reply.includes('Neema'));
});

test('loosely worded HoD follow-ups stay with the directory', () => {
  let ctx = getResponse('who is the authority of the CSE department').context;
  for (const [q, names] of [
    ['okay thank you i wanted to know about both electrical electronics and artificial intelligence departments', ['Sreena', 'Amrutha']],
    ['of ai department', ['Amrutha']],
  ]) {
    const r = getResponse(q, ctx);
    assert.equal(r.rule, 'hod', q);
    for (const name of names) assert.ok(r.reply.includes(name), `${q}: ${r.reply}`);
    assert.ok(!r.reply.includes('Neema'), r.reply);
    ctx = r.context;
  }
  assert.notEqual(getResponse('where is the ai department', ctx).rule, 'hod');
});

test('names are looked up on the college lists, not left to the model', () => {
  assert.match(getResponse('who is Sharika S').reply, /^Dr\. Sarika S is Professor in our Artificial Intelligence/);
  assert.match(getResponse('is there someone called shariga').reply, /Did you mean/);
  assert.match(getResponse('is there someone called zebulon').reply, /couldn't find/);
  assert.match(getResponse('can I know about a faculty named Sharika guys').reply, /Sarika S.*/);
  assert.match(getResponse('who is Dr. Ravi Eskumar').reply, /couldn't find/);
  assert.match(getResponse('who is Suji Pramila').reply, /Computer Science/);
  for (const q of ['so who is Ravi Eskumar', 'who is Isaac Newton', 'who is the prime minister of India', 'sakhil who is he?']) {
    assert.notEqual(getResponse(q).rule, 'person', q);
  }
});

test('questions about the college and corrections are answered from facts', () => {
  for (const q of ['Describe a-s-i-e-t', 'why should I come to ADI shankara', 'why should I go to this college',
    'what are some good qualities of this', 'describe adi shankara']) {
    const r = getResponse(q);
    assert.equal(r.rule, 'about', q);
    assert.match(r.reply, /founded in 2001|NAAC 'A' grade/);
  }
  const r = getResponse("You told me Ravi Eskumar is a distinguished professor in computer science but I don't think he's here");
  assert.equal(r.rule, 'correction');
  assert.ok(!r.reply.includes('Suji'), r.reply);
});

test('a name on its own is looked up, a near spelling is offered', () => {
  for (const q of ['sharika s', 'sarika s', 'Dr. Sarika S']) assert.match(getResponse(q).reply, /^Dr\. Sarika S is Professor/, q);
  assert.match(getResponse('is there any faculty called shariga s').reply, /Did you mean Dr\. Sarika S/);
  for (const q of ['hello', 'thank you', 'library', 'yes', 'ok', 'isaac newton']) assert.notEqual(getResponse(q).rule, 'person', q);
});

test('Punch speaks as the college', () => {
  for (const q of ['is there a hostel', 'where is the library', 'what courses do you offer', 'is there a college bus', 'who is the principal']) {
    const { reply } = getResponse(q);
    assert.match(reply, /\b(we|our|we're)\b/i, q);
    assert.doesNotMatch(reply, /\bASIET (has|is|offers|operates|awards)\b/, q);
  }
});

test('our fests are answered from facts, not guessed by the model', () => {
  assert.match(getResponse('tell me about brahma').reply, /techno-cultural festival/);
  assert.match(getResponse('what is ashwa medha').reply, /annual technical festival/);
  assert.match(getResponse('when is prayag').reply, /Data Science department.*don't have this year's date/);
  assert.equal(getResponse('what fests do we have').rule, 'fest-list');
  assert.notEqual(getResponse('who is lord brahma').rule, 'fest-named');
  assert.notEqual(getResponse('tell me about the onam festival').rule, 'fest-list');
});

test('questions about Brahma and Ashwamedha get the detail that was asked', () => {
  const cases = [
    ['when is brahma', /6 to 8 February 2026.*don't have the next dates/],
    ['when is ashwamedha', /5 February 2026.*don't have the next dates/],
    ['who performed at brahma', /Harisankar and Sayanora/],
    ['which singers came for brahma', /Harisankar and Sayanora/],
    ['who inaugurated brahma', /Shobana/],
    ['who was the chief guest of brahma', /Shobana/],
    ['what events are there in brahma', /Voice of Brahma/],
    ['how many days is brahma', /three days/],
    ['what competitions are in ashwamedha', /robotics/],
    ['what is band of brahma', /contests/],
  ];
  for (const [q, want] of cases) assert.match(getResponse(q).reply, want, q);
});

test('answers carry a fitting photo, and only then', () => {
  const src = (q, ctx) => getResponse(q, ctx).images?.map((i) => i.src).join(' ') || '';
  assert.match(src('tell me about brahma'), /brahma\/2026.*brahma\/2025/);
  assert.match(src('tell me about brahma 2024'), /^\S*2024-\S+ \S*2024-\S+ \S*2024-\S+$/);
  assert.match(src('what is ashwamedha'), /ashwamedha\/2026-sign/);
  assert.match(src('where is the library'), /library/);
  assert.match(src('where is the canteen'), /canteen/);
  assert.match(src('who is the principal'), /principal\.jpg/);
  assert.match(src('who is the hod of cse'), /faculties/);
  for (const q of ['hi', 'girls hostel', 'hostel fee', 'i am being ragged', 'what is a bank', 'is there bus to aluva', 'what is 2 plus 2']) assert.equal(src(q), '', q);
  const brahma = getResponse('what is brahma').context;
  for (const q of ['brahma 2024', 'what about 2024', 'and 2024?']) {
    assert.match(getResponse(q, brahma).reply, /2 March 2024/, q);
    assert.match(src(q, brahma), /2024-/, q);
  }
  assert.match(getResponse('ashwamedha 2022').reply, /on 22 December 2022.*paintball/);
  assert.match(src('ashwamedha 2022'), /2022-prize/);
  assert.match(getResponse('what about 2022', getResponse('what is ashwamedha').context).reply, /22 December 2022/);
  assert.match(getResponse('ashwamedha 2018').reply, /don't have details of Ashwamedha 2018/);
  assert.match(getResponse('brahma 2027').reply, /don't have the next dates/);
  assert.match(getResponse('brahma 2019').reply, /don't have details of Brahma 2019/);
  // A follow-up shows the thing it is about.
  const first = getResponse('where is the library');
  assert.match(src('what is the timing', first.context), /library/);
});

test('every photo the chat and the festival cards can show exists', async () => {
  const { existsSync } = await import('node:fs');
  const { brahma, ashwamedha } = await import('../src/data/festivals.js');
  const shown = [...brahma.editions.flatMap((e) => e.photos), ...ashwamedha.editions.flatMap((e) => e.photos)];
  for (const { src } of shown) assert.ok(existsSync(new URL(`../public${src}`, import.meta.url)), src);
  // One large photo, then full rows of three or of two.
  for (const e of [...brahma.editions, ...ashwamedha.editions]) assert.ok((e.photos.length - 1) % 3 === 0 || (e.photos.length - 1) % 2 === 0, e.year);
});

test('places in Kerala are recognised, also when slightly misheard', () => {
  assert.match(getResponse('is there a bus from alawa').reply, /^Yes, our college buses serve Aluva/);
  assert.match(getResponse('how do i come from trichur').reply, /don't see Thrissur.*5 km from Cochin/);
  assert.match(getResponse('any bus from perumbavor').reply, /Perumbavoor/);
  assert.match(getResponse('college bus from muvattupuzha').reply, /serve Muvattupuzha/);
  assert.equal(getResponse('is there a college bus').rule, 'transport');
  assert.notEqual(getResponse('who is from kottayam').rule, 'from-place');
});

test('ordinary words are not bent into names', async () => {
  const { asWritten } = await import('../src/data/vocabulary.js');
  const plain = 'can the student borrow drama books and attend classes about general knowledge before evening';
  assert.equal(asWritten(plain), plain);
});

test('"HoD of AI" means our AI and Data Science department', () => {
  for (const q of ['who is the hod of ai', 'Who is the head of AI?', 'ai hod']) {
    assert.match(getResponse(q).reply, /heads our Artificial Intelligence and Data Science department/);
  }
});

test('landmarks are read as one list', () => {
  const { reply } = getResponse("where is the college located");
  assert.doesNotMatch(reply, /Airport[^,]* and 6 km/);
});

test('what the recogniser made of the first voice test', () => {
  const ask = (q) => getResponse(q);
  assert.equal(ask('the hod of c s').rule, 'hod');
  assert.match(ask('the hod of c s').reply, /Computer Science/);
  for (const q of ['where a bus from a l u b a', 'is there a best from aloa']) {
    assert.match(ask(q).reply, /serve Aluva/, q);
  }
  for (const q of ['what is bhama', 'what is bhrama?']) assert.match(ask(q).reply, /techno-cultural/, q);
  assert.equal(ask('how are the academic performances of the students of adishankara engineering college').rule, 'academics');
});

test('the new mishearing fixes leave ordinary questions alone', () => {
  assert.doesNotMatch(getResponse('who is bhama').reply, /techno-cultural/);
  assert.notEqual(getResponse('what is the best to study').rule, 'from-place');
});

test('misses from the second voice test', () => {
  assert.match(getResponse('Who is the head of the Department of CS').reply, /Computer Science/);
  assert.match(getResponse('is there any bus from alluwa').reply, /serve Aluva/);
  assert.match(getResponse('What is brema').reply, /techno-cultural/);
  assert.equal(isUnclear('Is there any'), true);
  assert.equal(isUnclear('is there a canteen'), false);
});

// Kiosk/eval/visitor_*.tsv: a question and what a correct reply must match.
for (const file of ['visitor_dev.tsv', 'visitor_general.tsv', 'visitor_fresh.tsv', 'visitor_facts.tsv']) {
  test(`visitor questions: ${file}`, () => {
    const rows = readFileSync(new URL(`../../Kiosk/eval/${file}`, import.meta.url), 'utf8')
      .split(/\r?\n/).filter((l) => l && !l.startsWith('#')).map((l) => l.split('\t'));
    for (const [question, expected] of rows) {
      const { reply, matched } = getResponse(question);
      if (expected === 'MODEL') assert.equal(matched, false, question);
      else assert.ok(matched && new RegExp(expected, 's').test(reply), `${question}: ${reply}`);
    }
  });
}

test('a course named after an admission answer gets that course', () => {
  const first = getResponse('How do I apply for admission?');
  assert.match(getResponse('amtec computer science', first.context).reply, /M\.Tech in Computer Science/);
  assert.match(getResponse('what about mba', first.context).reply, /CMAT/);
});

// Follow-ups that lean on what was said before. Each line is one visitor.
const dialogues = [
  [['tell me about cse department', /Suji/], ['who is the hod', /Suji/], ['how many seats', /180/], ['what labs does it have', /Network/], ['what about ece', /Simulation/]],
  [['how many seats in ece', /120/], ['what about mechanical', /Mechanical/], ['who is its hod', /Jithesh/]],
  [['mba admission', /CMAT/], ['who is the hod', /Renjith/], ['thank you', /welcome/], ['what is the fee', /office/]],
  [['who is the principal', /Murali/], ['what is his phone number', /98808 55302/], ['where is his office', /F-01/]],
  [['who is sarika s', /Sarika/], ['what is her email', /reception/]],
  [['is there a hostel for girls', /300/], ['who is the warden', /^The Ladies Hostel.*44885\.$/], ['and for boys', /Eldose/]],
  [['is there a bus from aluva', /Aluva/], ['what about kothamangalam', /Kothamangalam/], ['what time', /bus timings/]],
  [['where is the canteen', /Canteen/], ['when does it close', /5:30 PM/]],
  [['tell me about mechanical', /Jithesh/], ['who heads it', /Jithesh/], ['when was it started', /2006/], ['any awards', /ASME/]],
  [['placement details', /Placement/], ['contact number', /96058 23974/], ['is htc coming', /HTC Global/]],
  [['btech admission', /KEAM/], ['last date', /don't have/], ['cse', /./]],
  [['Where are the college buses?', /30 college buses/], ['im from UC college stop. which bus should i boarrd?', /UC College is in Aluva.*Ponjassery-Aluva/]],
  [['Where are the college buses?', /30/], ['im from aluva', /Ponjassery-Aluva/], ['uc college', /Aluva/]],
  [['which bus should i take from muvattupuzha', /Kuruppampady/], ['i am from thrissur, which bus should i board', /don't see Thrissur/], ['which bus should i board', /nearest town/]],
  // Not follow-ups, whatever came before.
  [['tell me about the library', /Library/], ['college timing', /8:50 AM/], ['what time is it', /It's/]],
  [['tell me about cse department', /Suji/], ['where is the office', /F-02/], ['which companies came for placement', /HTC/]],
  [['is ther any medical courses?', /Biomedical/], ['i mean is there any medical courses like mbbs', /MBBS/]],
];
for (const turns of dialogues) {
  test(`dialogue: ${turns.map(([q]) => q).join(' / ')}`, () => {
    let context;
    for (const [question, expected] of turns) {
      const out = getResponse(question, context);
      assert.match(out.reply, expected, question);
      context = out.context;
    }
  });
}

test('a general question ends the topic', () => {
  const first = getResponse('tell me about cse department');
  const general = getResponse('what is machine learning', first.context);
  assert.equal(general.matched, false);
  assert.equal(getResponse('tell me more', general.context).matched, false);
});

// Seen on the kiosk, 1 January 2027.
test('a place is answered with where it is, however it is asked', () => {
  const places = ['canteen', 'library', 'hostel', 'principal office', 'placement cell', 'office', 'exam cell',
    'washroom', 'auditorium', 'seminar hall', 'ai department', 'cse department', 'parking', 'gym', 'bank', 'main gate', 'reception'];
  const asks = ['where is the X', 'there is the X', 'wheres the X', 'X where', 'X location', 'location of X', 'how to go to X',
    'show me the X', 'take me to X', 'can you tell me where the X is', 'i want to go to X', 'which floor is the X', 'X evide'];
  for (const place of places) {
    for (const ask of asks) {
      const q = ask.replace('X', place);
      assert.match(getResponse(q).reply, /Show me the way|not marked on my map|security gate/, q);
    }
  }
});

test('a misheard question is offered back, and the pick is answered', () => {
  const heard = {
    'where is the candy': 'Where is the canteen?', 'where is the auditorial': 'Where is the auditorium?',
    'who is the hot of cse': 'Who is the HOD of CSE?', 'college fish': 'What are the fees?',
    'how many sheets in cse': 'How many seats are there in CSE?', 'candy dining': 'What are the canteen timings?',
    'what laps are there in cse': 'What labs are there in CSE?', 'knack grade': 'What is the NAAC grade?',
    'hostile rules': 'What are the hostel rules?', 'what is tinkle hub': 'What is TinkerHub?',
  };
  for (const [question, meant] of Object.entries(heard)) {
    const out = getResponse(question);
    assert.equal(out.options?.[0], meant, question);
    assert.ok(out.options.length <= 2 && out.reply.includes(meant), question);
    const direct = getResponse(meant).reply;
    assert.equal(getResponse('yes', out.context).reply, direct, question);
    assert.equal(getResponse(meant, out.context).reply, direct, question);
    assert.match(getResponse('no', out.context).reply, /other words/);
    // A new question drops the offer.
    const next = getResponse('who is the principal', out.context);
    assert.match(next.reply, /Murali/);
    assert.ok(!getResponse('yes', next.context).options);
  }
  const two = getResponse('best timings');
  assert.equal(two.options.length, 2);
  assert.equal(getResponse('the second one', two.context).reply, getResponse(two.options[1]).reply);
  assert.equal(getResponse(getResponse('where is the candy').options[0]).action?.block, 'canteen');
});

test('every question offered has an answer', () => {
  for (const q of OFFERED_QUESTIONS) {
    const out = getResponse(q);
    assert.ok(out.matched && !out.options, q);
  }
});

test('ordinary questions are not turned into a guess', () => {
  for (const q of ['where is the hospital', 'where is the kitchen', 'where is paris', 'where is delhi', 'where is kochi',
    'where is the taj mahal', 'where is my friend', 'what is candy']) {
    assert.equal(getResponse(q).matched, false, q);
  }
});

test('a word Punch does not know never reaches the model', () => {
  // Said on the kiosk on 1 January 2027; the model made up an actor.
  const out = getResponse('why should i choose radi shankara');
  assert.deepEqual(out.options, ['Why should I choose Adi Shankara?']);
  assert.match(getResponse('yes', out.context).reply, /NAAC 'A'.*KIRF 2025/);
  for (const q of ['tell me about zorblax', 'what is gropple', 'nale class undo', 'who is radimir petrovane']) {
    assert.equal(getResponse(q).matched, true, q);
  }
  // Real subjects still go to it.
  for (const q of ['what is photosynthesis', 'explain kubernetes', 'what is a transistor', 'how does chatgpt work', 'what is blockchain',
    'explain backpropagation', 'tell me a story']) {
    assert.equal(getResponse(q).matched, false, q);
  }
});

test('labs: where they are, and which lab is meant', () => {
  let context;
  for (const q of ['where is the ai lab', 'where is this lab', 'could you give me directions to this location of these lambs']) {
    const out = getResponse(q, context);
    assert.match(out.reply, /first floor of the Mech & AI Block/, q);
    assert.equal(out.action?.floor, 'abh-1', q);
    context = out.context;
  }
  assert.match(getResponse('where is the mechanical lab').reply, /ground floor/);
  assert.match(getResponse('where are the cse labs').reply, /not marked on my map/);
  assert.match(getResponse('where is the lab').reply, /Which lab/);
  assert.match(getResponse('labs in cse').reply, /Network Programming/);
});

test('department achievements and projects: every photo exists, and the chat shows them', () => {
  for (const [key, work] of Object.entries(departmentWork)) {
    for (const item of [...(work.achievements || []), ...(work.projects || [])]) {
      assert.ok(item.title, key);
      if (item.image) assert.ok(existsSync(new URL(`../public${item.image}`, import.meta.url)), item.image);
    }
    const titles = workOf(key).achievements.map((w) => w.title);
    assert.equal(new Set(titles).size, titles.length, key);
  }
  const won = getResponse('achievements of robotics department');
  assert.match(won.reply, /NAVIG8/);
  assert.ok(won.images.length >= 2);
  assert.match(getResponse('projects of eee department').reply, /Healthcare Assistant/);
});
