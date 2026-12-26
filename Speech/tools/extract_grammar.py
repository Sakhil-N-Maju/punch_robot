#!/usr/bin/env python3
"""Regenerate data/grammar_words.json from punch-kiosk's chat content.

    python3 tools/extract_grammar.py [--check]

Reads punch-kiosk/src/data/chatEngine.js and asietContent.js (JS, not
parsed as JS -- see below) and writes the union of every quoted string
literal's individual words, lowercased and deduplicated, to
data/grammar_words.json.

Why regex on JS source instead of a real parser: this project has no
JS-in-Python bridge and pulling in a JS engine (or a Python JS parser
dependency) for one small word-list extraction is a lot of dependency for
not much -- string literals in these two files are all plain 'single' or
"double" quoted (confirmed by inspection, no backtick template literals
carry vocabulary-bearing text outside of runtime-interpolated ${...}
sentences in chatEngine.js's respond() functions, which are skipped on
purpose: they're assembled at runtime from data already captured elsewhere
in the same file, e.g. institution.address itself, and mixing in the ${}
placeholder syntax would pollute the word list). If asietContent.js ever
starts using template literals for real content, this needs a look.

--check: exit 1 if data/grammar_words.json is out of date instead of
writing it -- for a pre-commit/CI check, not currently wired into one.

Output is NOT used by the STT recognizer unless SPEECH_STT_GRAMMAR_ENABLED
is explicitly set -- see config.py and README "Design decisions" for why
this is off by default (a Vosk closed grammar restricts recognition to
ONLY sequences of these words, which breaks free-form questions; it's kept
for a possible future closed-vocabulary prompt, not the main Q&A path).
"""

import argparse
import json
import os
import re
import sys

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
SOURCE_FILES = [
    os.path.join(REPO_ROOT, "punch_kiosk", "src", "data", "chatEngine.js"),
    os.path.join(REPO_ROOT, "punch_kiosk", "src", "data", "asietContent.js"),
]
OUTPUT_PATH = os.path.join(os.path.dirname(__file__), "..", "data", "grammar_words.json")

# Single- or double-quoted JS string literals, respecting \-escapes so a
# string containing an escaped quote (e.g. "Kerala's" written as 'Kerala\'s'
# -- doesn't happen today, both files prefer the other quote style, but
# don't rely on that) isn't truncated early.
_STRING_LITERAL_RE = re.compile(r"'(?:[^'\\]|\\.)*'|\"(?:[^\"\\]|\\.)*\"")

# Function words filtered out so the list stays focused on the
# ASIET-specific / domain vocabulary chatEngine actually needs help with
# (proper nouns, department names, campus terms) -- see Speech/notes.md
# "Language / accent limitations". Not exhaustive; small and deliberate.
_STOPWORDS = {
    "a", "an", "the", "is", "are", "was", "were", "be", "been", "being",
    "of", "in", "on", "at", "to", "for", "and", "or", "but", "not", "no",
    "it", "its", "this", "that", "these", "those", "as", "by", "with",
    "from", "your", "you", "i", "me", "my", "we", "us", "our", "he",
    "she", "they", "them", "their", "do", "does", "did", "has", "have",
    "had", "will", "would", "can", "could", "should", "what", "who",
    "whats", "where", "when", "why", "how", "please", "hi", "hey",
}

_WORD_RE = re.compile(r"[a-zA-Z]+")


def extract_words(js_source):
    words = set()
    for literal in _STRING_LITERAL_RE.findall(js_source):
        inner = literal[1:-1]
        for token in _WORD_RE.findall(inner):
            w = token.lower()
            if len(w) >= 3 and w not in _STOPWORDS:
                words.add(w)
    return words


def build_word_list():
    all_words = set()
    for path in SOURCE_FILES:
        with open(path, encoding="utf-8") as f:
            all_words |= extract_words(f.read())
    return sorted(all_words)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true",
                         help="exit 1 if the output file is stale instead of writing it")
    args = parser.parse_args(argv)

    words = build_word_list()

    if args.check:
        try:
            with open(OUTPUT_PATH, encoding="utf-8") as f:
                current = json.load(f)
        except FileNotFoundError:
            current = None
        if current != words:
            print(f"{OUTPUT_PATH} is stale ({len(current or [])} words on disk, "
                  f"{len(words)} words extracted) -- run without --check to regenerate.",
                  file=sys.stderr)
            return 1
        print(f"{OUTPUT_PATH} is up to date ({len(words)} words).")
        return 0

    os.makedirs(os.path.dirname(OUTPUT_PATH), exist_ok=True)
    with open(OUTPUT_PATH, "w", encoding="utf-8") as f:
        json.dump(words, f, indent=2)
        f.write("\n")
    print(f"wrote {len(words)} words to {OUTPUT_PATH}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
