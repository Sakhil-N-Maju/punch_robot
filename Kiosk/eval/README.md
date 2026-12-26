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
was written for. A search by meaning is the next thing to compare.

History: on 2026-12-26 the held-out set scored 63/64. "Who is the managing
trustee?" was then added to the rules, so that one item is no longer held out.
