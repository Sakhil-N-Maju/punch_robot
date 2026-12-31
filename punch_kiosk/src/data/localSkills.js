// localSkills — answers that must never depend on a model or a network:
// emergencies, the clock, and simple arithmetic. chatEngine.js tries these
// before its own rules, so they work with every other service switched off.

// Checked first. A public robot will eventually hear one of these, and the
// reply must be fixed, immediate and offline. 14416 is Tele-MANAS, India's
// national mental health helpline; 112 is the national emergency number.
const SELF_HARM = /\b(kill(ing)? myself|end(ing)? my life|suicid\w*|want to die|don'?t want to live|hurt(ing)? myself|harm(ing)? myself)\b/;
// Things that mean somebody may need help right now. A false alarm costs one
// extra sentence; a miss leaves a visitor without help, so lean towards matching.
const EMERGENCY = new RegExp('\\b(' + [
  "there('s| is) a fire", 'on fire', 'caught fire', 'fire in the',
  'fainted', '(feels?|feeling) (faint|dizzy)', '(someone|somebody|students?|person|friend|he|she|man|woman|girl|boy|they) (is |are |has |have |just )?faint(s|ing)?', 'unconscious', 'collapsed', '(friend|someone|somebody|he|she) (has |just )?passed out(?! (of|from|in \\d))',
  "not breathing", "(can't|cannot|unable to) breathe?", 'choking', 'heart attack', 'chest pain', 'having a stroke',
  'seizures?', '(having|has|got) (a )?fits?', 'bleeding(?! edge)', '(badly|seriously) (hurt|injured)', 'electric shock', 'electrocuted',
  '(snake|dog) ?bite', 'bitten by a (snake|dog)',
  '(had|met with|been) an accident', "there('s| is) (been )?an accident",
  'ambulance', 'medical (emergenc(y|ies)|help)',
  '(need|get|call|find) (me )?(a |an |the )?(doctor|nurse|medic|first aid)',
  "(is there|where is|where's|where can i find) (a |an |the )?(doctor|nurse|first aid|sick room|medical room)(?! (on|in|at) (the )?(campus|college))",
  '(friend|someone|somebody|he|she|person|i) (is |am |feels? |feeling )?(very |really )?(sick|ill|unwell)',
  "(friend|someone|somebody|he|she|person|i|i'm) (is |am )?not (feeling )?well(?! (versed|aware|known))",
].join('|') + ')\\b');
// The bare word, as in "help, emergency". Ragging emergencies are left to the
// anti-ragging rule, and asking for the emergency exit is a question about the building.
const EMERGENCY_WORD = /\bemergenc(y|ies)\b(?! exits?\b)/;

const SELF_HARM_REPLY = "I'm really glad you told me. You deserve support from a person right now. Please call Tele-MANAS on 14416, free and open all day, or speak to someone at the reception desk. If you are in immediate danger, call 112.";
const EMERGENCY_REPLY = 'Please alert the nearest staff member now and call 112 for emergency help.';

const WORD_OPS = [
  [/\b(multiplied by|times|into)\b/g, '*'],
  [/(?<=\d)\s*[x×]\s*(?=\d)/g, '*'],
  [/\b(divided by|over)\b|÷/g, '/'],
  [/\bplus\b/g, '+'],
  [/\bminus\b/g, '-'],
  [/\b(percent|per cent|%)\s+of\b|%\s*of\b/g, '% '],
];

// A tiny precedence parser: digits and + - * / % ( ) only, never eval().
function evaluate(expression) {
  const tokens = expression.match(/\d+(\.\d+)?|[-+*/%()]/g);
  if (!tokens) return null;
  let i = 0;
  const factor = () => {
    const t = tokens[i++];
    if (t === '-') return -factor();
    if (t === '(') { const v = sum(); if (tokens[i++] !== ')') throw new Error('paren'); return v; }
    if (!/^\d/.test(t || '')) throw new Error('number');
    return Number(t);
  };
  const term = () => {
    let v = factor();
    while (['*', '/', '%'].includes(tokens[i])) {
      const op = tokens[i++];
      // "15 % 200" comes from "15 percent of 200".
      v = op === '*' ? v * factor() : op === '/' ? v / factor() : (v / 100) * factor();
    }
    return v;
  };
  const sum = () => {
    let v = term();
    while (tokens[i] === '+' || tokens[i] === '-') v = tokens[i++] === '+' ? v + term() : v - term();
    return v;
  };
  try {
    const value = sum();
    return i === tokens.length && Number.isFinite(value) ? value : null;
  } catch {
    return null;
  }
}

function arithmetic(query) {
  let q = query.replace(/^(what('s| is)|whats|calculate|how much is|compute)\s+/, '').replace(/[?=.\s]+$/, '');
  for (const [pattern, op] of WORD_OPS) q = q.replace(pattern, op);
  // Only a pure expression with at least one operator counts.
  if (!/^[\d\s.+\-*/%()]+$/.test(q) || !/\d\s*[+\-*/%]/.test(q)) return null;
  const value = evaluate(q);
  return value === null ? null : `That comes to ${Math.round(value * 10000) / 10000}.`;
}

function clock(query, now) {
  if (/\b(what('s| is)?|tell me) (the )?time\b(?! (complexity|machine|travel|zones?|series|table|management|dilation|value|limit|taken|of|for|to|do|does|did|will|should|can)\b)|\btime is it\b|\bcurrent time\b|\btime now\b/.test(query)) {
    return `It's ${now.toLocaleTimeString('en-IN', { hour: 'numeric', minute: '2-digit', hour12: true })}.`;
  }
  if (/\b(what|which) day is (it|today)\b|\btoday'?s date\b|\bwhat('s| is) the date\b|\bdate today\b|\bwhat day is it today\b/.test(query)) {
    return `Today is ${now.toLocaleDateString('en-IN', { weekday: 'long', day: 'numeric', month: 'long', year: 'numeric' })}.`;
  }
  return null;
}

// Returns { id, reply } or null. `query` is already lower-cased and trimmed.
export function localSkill(query, now = new Date()) {
  const q = query.replace(/’/g, "'");
  if (SELF_HARM.test(q)) return { id: 'safety', reply: SELF_HARM_REPLY };
  if (EMERGENCY.test(q) || (EMERGENCY_WORD.test(q) && !/ragg/.test(q))) return { id: 'emergency', reply: EMERGENCY_REPLY };
  const time = clock(q, now);
  if (time) return { id: 'clock', reply: time };
  const sum = arithmetic(q);
  if (sum) return { id: 'math', reply: sum };
  return null;
}
