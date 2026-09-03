# `data/sources/` — reviewed text a human put here on purpose

Anything in this folder (`.md` or `.txt`) is ingested into the retrieval index
alongside `punch-kiosk/src/data/asietContent.js`, and can be quoted back to a
visitor in Punch's voice.

**So only put text here that someone has read and is willing to stand behind.**
That is the entire admission policy, and it is why there is no crawler in this
service — see `../../README.md` "No web scraper" and `ingest.py`'s module
docstring for the argument.

Format: plain paragraphs separated by blank lines. Markdown headings (`#`)
become the citation title a visitor sees, so give each section a heading that
reads well on its own:

```markdown
# Hostel fees 2026-27

The Boys' and Girls' Hostels are allotted through the Admissions Office.
Fee structure and allotment details are available at the UG counter.
```

Prefer adding a fact to `asietContent.js` when it belongs there — the kiosk's
detail panels show that file, so a fact added here is answerable in chat but
invisible on screen, which is a confusing split. Use this folder for things
that genuinely are not panel content: a dated notice, a saved page, a printed
circular.

`README.md` and any filename starting with `_` are skipped by the ingester
(`ingest.py`), so this file is not in the index — a visitor's question should
never be able to retrieve the project's own notes.
