"""Text clean-up on both sides of the voice.

for_speech(): on-screen text -> text a TTS voice reads properly.
fix_transcript(): join letters Vosk hears spelled out ("h o d" -> "hod").
"""

import re

_EXPAND = [
    (r"\bDr\.", "Doctor"), (r"\bProf\.", "Professor"), (r"\bSri\b", "Shree"),
    (r"\bDept\.?(?=\s|$)", "Department"), (r"\bB\.\s?Tech\b", "B Tech"),
    (r"\bM\.\s?Tech\b", "M Tech"), (r"\bIEEE\b", "I triple E"),
    (r"\b[Hh]o[Dd]s\b", "heads of department"), (r"\bH[Oo]D\b", "head of department"),
    (r"\bAI\s*&\s*DS\b", "A I and Data Science"),
    (r"\b(CSE|ECE|EEE|KTU|MCA|MBA|AI|ML|DS|IT|NBA)\b", lambda m: " ".join(m.group(1))),
]

# Names the voice says wrongly, respelled for the ear. Spoken text only; the
# screen keeps the real spelling.
_PRONOUNCE = [
    (r"\bAdi\s+Sh?ankara\b", "Ah dee Shung kuh ruh"),
]

_SPELLED = ("asiet", "cse", "ece", "eee", "hod", "mca", "mba", "ktu", "ieee")


def _phone(match):
    digits = re.sub(r"\D", "", match.group(0))
    plus = "plus " if match.group(0).startswith("+") else ""
    return plus + ", ".join(" ".join(part) for part in _groups(digits))


def _groups(digits):
    """Read a long number in short runs, as a person would."""
    head = len(digits) % 5
    if head:
        yield digits[:head]
    for i in range(head, len(digits), 5):
        yield digits[i:i + 5]


def for_speech(text, respell=True):
    """respell=False for a voice that is given names as sounds."""
    t = re.sub(r"[*_`#]+", "", text)                      # markdown
    t = re.sub(r"[\U0001F300-\U0001FAFF\u2600-\u27BF\uFE0F]", "", t)  # emoji
    t = re.sub(r"(?m)^\s*[•\-]\s*", "", t)                # bullets
    t = re.sub(r"https?://(www\.)?", "", t)
    t = re.sub(r"([\w.+-]+)@([\w-]+(?:\.[\w-]+)+)",
               lambda m: "%s at %s" % (m.group(1).replace(".", " dot "),
                                       m.group(2).replace(".", " dot ")), t)
    t = re.sub(r"(?<=\w)\.(?=(?:in|com|org|edu|ac)\b)", " dot ", t)
    t = re.sub(r"(?:\+\d{1,3}[\s-]?)?\b\d(?:[\s-]?\d){8,}\b", _phone, t)
    t = re.sub(r"(?:₹|\bRs\.?)\s?([\d,]+(?:\.\d+)?)(\s?(?:lakh|crore)s?)?",
               lambda m: "%s%s rupees" % (m.group(1).replace(",", ""), m.group(2) or ""), t)
    t = re.sub(r"\s*→\s*", ", then ", t)
    t = re.sub(r"(?<=\d|M)\s*[–—]\s*(?=\d)", " to ", t)
    for pattern, replacement in _EXPAND:
        t = re.sub(pattern, replacement, t)
    for pattern, replacement in _PRONOUNCE if respell else ():
        t = re.sub(pattern, replacement, t, flags=re.IGNORECASE)
    t = t.replace("&", " and ").replace("·", ", ")
    t = re.sub(r"\s*\n+\s*", ". ", t.strip())
    t = re.sub(r"([.!?:,])\.", r"\1", t)
    return re.sub(r"\s{2,}", " ", t).strip()


def mood_of(text):
    """How the face should feel about a sentence: happy, sorry or neutral."""
    t = text.lower()
    if re.search(r"\b(sorry|unfortunately|can't|cannot|couldn't|don't know|not sure|not available)\b", t):
        return "sorry"
    if re.search(r"\b(hello|hi|welcome|thank|thanks|glad|happy|great|congratulations|good (morning|afternoon|evening)|bye)\b", t):
        return "happy"
    return "neutral"


def fix_transcript(text):
    for word in _SPELLED:
        text = re.sub(r"\b%s\b" % " ".join(word), word, text)
    return text
