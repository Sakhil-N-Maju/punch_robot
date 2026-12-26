# Chat evaluation questions

`label<TAB>question`. Labels: `campus`, `general`, `local`, `greet`, `safety`.

- `dev.tsv`: use these to tune rules and the router.
- `heldout.tsv`: do not tune on these. Report the score on them.

Both were written by Claude, the same author as the router, not collected from
visitors, so scores on them flatter the system. Replace them with real hall
questions (with consent) as soon as there are some.

History: on 2026-12-26 the held-out set scored 63/64. "Who is the managing
trustee?" was then added to the rules, so that one item is no longer held out.
