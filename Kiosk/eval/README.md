# Chat evaluation questions

`label<TAB>question`. Labels: `campus`, `general`, `local`, `greet`, `safety`.

- `dev.tsv`: use these to tune rules and the router.
- `heldout.tsv`: do not tune on these. Report the score on them.

Both were written by Claude, the same author as the router, not collected from
visitors, so scores on them flatter the system. Replace them with real hall
questions (with consent) as soon as there are some.

## Local model, general questions (2026-12-26)

Ollama on a laptop (RTX 5060), one run each, marked by Claude.

| Model and prompt | Set | Wrong or unusable | Partly |
|---|---|---|---|
| qwen3.5:2b, old prompt | dev (30) | 13 | 3 |
| qwen3.5:2b, new prompt | dev (30) | 3 | 4 |
| qwen3.5:4b, new prompt | dev (30) | 0 | 2 |
| qwen3.5:2b, old prompt | held-out (25) | 10 | 3 |
| qwen3.5:2b, new prompt | held-out (25) | 5 | 1 |

The new prompt was adopted. Its remaining held-out errors are mostly
confident wrong facts. Those held-out answers have now been read, so a later
prompt change needs fresh questions for an unbiased score.

## Search (retrieval.tsv)

`set<TAB>question<TAB>accepted facts`. Run `python3 ../ragd/tools/retrieval_eval.py`
from this folder. No model is needed. 2026-12-26, right fact returned:

| | dev (25) | held-out (25) |
|---|---|---|
| before | 12 | 14 |
| one fact per "About" chunk, matching words | 22 | 17 |

The gap between the two shows that the word list mostly helps the wording it
was written for.

Search by meaning (all-minilm in Ollama), 2026-12-28, one run on a laptop with
`ragd/compare_matching.bat`. Gate and mix weight picked on dev. **Not adopted.**

| | dev (25) | held-out (25) | website (26) | off-topic refused: dev (30), held-out (25) |
|---|---|---|---|---|
| matching words (in use) | 24 | 18 | 23 | 12, 14 |
| meaning only | 21 | 18 | 21 | 26, 23 |
| both, words 0.7 | 24 | 19 | 20 | 25, 23 |

One more held-out question is not worth three fewer website questions. The
router sends most off-topic questions to the general path before any search, so
the last column matters less than it looks.

History: on 2026-12-26 the held-out set scored 63/64. "Who is the managing
trustee?" was then added to the rules, so that one item is no longer held out.

## Visitor questions through the kiosk rules (2026-12-31)

`question<TAB>pattern a correct reply must match`; `MODEL` means no rule may
answer. Run `node run_visitor.mjs visitor_dev.tsv --all`; `npm test` in
`punch_kiosk` runs all three files.

| Set | Before | After |
|---|---|---|
| visitor_dev.tsv, tuned on | 79/206 | 206/206 |
| visitor_fresh.tsv, first run after tuning | 32/71 | 68/71 |

One of the three fresh misses was a capital letter in the pattern. All have since
been fixed, so that file is no longer fresh. `visitor_general.tsv` guards against
rules taking general questions. Claude wrote the questions and the rules, so
real visitors will score lower.

`check_model.bat` puts `model_check.tsv` (40 questions no rule answers) through
the search and the local model, for a person to mark.

First run on the laptop with qwen3.5:2b (31 Dec, marked by Claude, 40 questions):
22 campus answers had 7 refusals of facts we hold and 3 wrong or garbled replies;
the general ones had 2 wrong (it called Adi Shankaracharya a Vaishnava saint, and
named a GATE book it made up). Those campus topics now have fixed answers, and
`model_check.tsv` has been replaced with new questions.
