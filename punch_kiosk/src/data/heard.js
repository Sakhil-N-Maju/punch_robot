// What to do with speech that did not come through clearly: ask the visitor to
// say it again instead of guessing an answer.
import { localSkill } from './localSkills.js';

export const REPEAT_REPLY = "Sorry, I didn't get you. Could you please repeat?";

// Sounds and stray little words that are not a question on their own.
const NOT_A_QUESTION = new Set(['uh', 'uhh', 'um', 'umm', 'uhm', 'hm', 'hmm', 'mm', 'mmm', 'mhm', 'ah', 'er', 'erm', 'oh', 'huh',
  'a', 'an', 'the', 'and', 'so', 'is', 'of', 'to', 'i',
  // The start of a question with the rest missing.
  'what', 'who', 'where', 'when', 'which', 'are', 'was']);

// Only the browser's recogniser reports a confidence (0 means "not given").
const MIN_CONFIDENCE = 0.5;

export function isUnclear(text, confidence = 0) {
  const said = String(text ?? '').toLowerCase().trim();
  // A possible call for help is always answered, however unsure the recogniser is.
  const skill = localSkill(said);
  if (skill && (skill.id === 'safety' || skill.id === 'emergency')) return false;
  const words = said.match(/[\p{L}\p{N}]+/gu) || [];
  if (words.every((w) => NOT_A_QUESTION.has(w))) return true;
  // Cut off before the thing being asked about: "is there any".
  if (/^(is|are) there( (a|an|any))?$/.test(words.join(' '))) return true;
  return confidence > 0 && confidence < MIN_CONFIDENCE;
}
