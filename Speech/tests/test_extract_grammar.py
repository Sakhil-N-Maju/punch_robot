"""Tests for tools/extract_grammar.py's pure word-extraction logic, against
a synthetic JS snippet -- NOT the real chatEngine.js/asietContent.js, so
this doesn't get brittle every time kiosk content changes (see
tools/extract_grammar.py's own docstring for the --check mode that does
look at the real files)."""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "tools"))

from extract_grammar import extract_words  # noqa: E402


_SAMPLE_JS = """
export const institution = {
  name: 'Adi Shankara Institute of Engineering and Technology',
  shortName: "ASIET",
  address: 'Vidya Bharathi Nagar, Mattoor, Kalady',
};
const rules = [
  { test: (q) => hasAny(q, ['hostel', 'accommodation', 'dormitory']) },
  { test: (q) => hasAny(q, ['the', 'a', 'is']) },  // pure stopwords
];
"""


def test_extracts_proper_nouns_and_keywords():
    words = extract_words(_SAMPLE_JS)
    for expected in ("adi", "shankara", "institute", "asiet", "kalady", "hostel", "accommodation", "dormitory"):
        assert expected in words, f"expected {expected!r} in {sorted(words)}"


def test_filters_stopwords_and_short_tokens():
    words = extract_words(_SAMPLE_JS)
    for excluded in ("the", "a", "is", "of"):
        assert excluded not in words


def test_lowercases_and_dedupes():
    words = extract_words("const a = 'ASIET'; const b = \"asiet\";")
    assert words == {"asiet"}


def test_empty_source_gives_empty_set():
    assert extract_words("const x = 5; function f() { return x; }") == set()
