"""Checking a generated answer before a visitor is allowed to see it.

This is the module that earns the right to put a language model on this
kiosk at all.

``punch-kiosk/src/data/chatEngine.js``'s header states the project's original
reason for refusing an LLM: "every answer is traceable to a verified fact, so
Punch never invents a phone number or a deadline." A retrieval layer plus a
careful prompt makes that *likely*. It does not make it true -- a 4-bit 1.5B
model asked "what's the admissions number" with the right chunk in front of it
will still, some fraction of the time, produce a plausible ten-digit number
that is not the one in the chunk. Prompting cannot fix that, because the model
is not consulting the prompt when it emits the seventh digit.

So the guarantee is restored mechanically, after generation:

    **Every phone number, email address, website, year, percentage, currency
    amount and bare number in the answer must appear in the retrieved context.
    If one does not, the answer is discarded and Punch says it does not know.**

This is a strictly weaker check than "the answer is correct" -- a model can
still misattribute a number that IS in the context (quote the Principal's
phone as the admissions line). It is, however, exactly the check that closes
the specific failure the project was worried about, and it is fully
deterministic and testable, which "the answer is correct" is not. What the
guard cannot cover is written down in README.md "What this does not
guarantee"; it should not be quietly assumed to cover more.

Everything here is pure text processing -- no model, no network, no config
object -- so tests exercise the real check.
"""

import re

# --- what counts as a verifiable claim ------------------------------------
# Order matters: emails and URLs are extracted (and masked out) before bare
# numbers, so a "2026" inside "admissions.adishankara.ac.in/2026" isn't
# double-counted as a standalone year.

_EMAIL_RE = re.compile(r"\b[\w.+-]+@[\w-]+\.[\w.-]+\b")
_URL_RE = re.compile(
    r"\b(?:https?://)?(?:[\w-]+\.)+(?:com|org|net|edu|in|ac\.in|co\.in)"
    r"(?:/[\w./#?=&%-]*)?\b",
    re.IGNORECASE,
)
# A phone number as they appear in this content: +91 98808 55302, 0484-2463825.
_PHONE_RE = re.compile(r"(?:\+?\d[\d\s\-()]{7,}\d)")
_PERCENT_RE = re.compile(r"\b\d+(?:\.\d+)?\s?%")
_MONEY_RE = re.compile(
    r"(?:₹|Rs\.?\s?|INR\s?|rupees?\s?)\s?\d[\d,.]*\s*(?:crore|lakh|cr|l)?",
    re.IGNORECASE,
)
_NUMBER_RE = re.compile(r"\b\d+(?:\.\d+)?\b")


def _digits(text):
    return re.sub(r"\D", "", text or "")


def _normalise(text):
    """Lowercase, collapse whitespace. Used for substring comparisons so that
    a line break or double space in the context never causes a false alarm."""
    return re.sub(r"\s+", " ", (text or "").lower()).strip()


def extract_claims(text):
    """Pull every independently-checkable token out of an answer.

    Returns {category: [tokens]}. Categories are separate because they are
    verified differently -- a phone number matches on digits regardless of
    formatting, a year has to match on a word boundary so that "20" does not
    silently 'match' "2020".
    """
    remaining = text or ""
    claims = {}

    def take(name, regex):
        nonlocal remaining
        found = regex.findall(remaining)
        if found:
            claims[name] = [f if isinstance(f, str) else f[0] for f in found]
        remaining = regex.sub(" ", remaining)

    take("email", _EMAIL_RE)
    take("url", _URL_RE)
    take("money", _MONEY_RE)
    take("percent", _PERCENT_RE)
    take("phone", _PHONE_RE)
    take("number", _NUMBER_RE)
    return claims


def _claim_supported(category, claim, context, context_digits):
    if category == "phone":
        # Formatting varies wildly between the answer and the source
        # ("+91 98808 55302" vs "+919880855302"), so compare digit strings.
        # Require at least 6 digits before trusting a digit-substring match,
        # otherwise fall back to exact word-boundary check so a masked short
        # digit span can never bypass verification.
        d = _digits(claim)
        if len(d) < 6:
            return re.search(rf"(?<!\d){re.escape(claim)}(?!\d)", context) is not None
        return d in context_digits
    if category in ("email", "url"):
        return _normalise(claim).rstrip("/.,") in context
    if category == "money":
        # Compare on digits plus the scale word, so "₹2.99 Crore" matches
        # "₹2.99 Crore" but not "₹2.99 Lakh".
        d = _digits(claim)
        scale = ""
        low = claim.lower()
        for word in ("crore", "lakh"):
            if word in low:
                scale = word
        if not d:
            return False
        for m in _MONEY_RE.findall(context):
            if _digits(m) == d and (not scale or scale in m.lower()):
                return True
        return False
    if category == "percent":
        return _normalise(claim).replace(" ", "") in context.replace(" ", "")
    # Bare numbers: word-boundary match, so 20 does not match 2001.
    return re.search(rf"(?<!\d){re.escape(claim)}(?!\d)", context) is not None


def verify_grounded(answer, context):
    """Return (ok, unsupported) where unsupported is [(category, claim)].

    ``context`` must be the exact text that was sent to the model
    (Retrieval.context_text()), not the corpus and not a re-retrieval -- the
    claim being checked is "the model did not invent this", and that is only
    meaningful against what the model actually saw.
    """
    ctx = _normalise(context)
    ctx_digits = _digits(context)
    unsupported = []
    for category, claims in extract_claims(answer).items():
        for claim in claims:
            claim = claim.strip()
            if not claim:
                continue
            if not _claim_supported(category, claim, ctx, ctx_digits):
                unsupported.append((category, claim))
    return (not unsupported), unsupported


# --- shaping the answer for the kiosk -------------------------------------

# Small instruction-tuned models like to preface. These are stripped rather
# than treated as a failure: the substance after them is usually fine, and
# refusing over a preamble would make Punch needlessly unhelpful.
# The lead-in clause must end at a comma or colon, never at a full stop:
# "[^.!?]{0,60}[.,:]" looks equivalent but is not, because [.,:] can match the
# sentence-ending period and swallow the entire answer. "from" is deliberately
# not in the alternation -- "From 9am to 5pm, the library is open" is an
# answer, not a preface.
_PREFACE_RE = re.compile(
    r"^\s*(?:(?:based on|according to|as per)\b[^.!?,:]{0,60}[,:]\s*"
    r"|answer\s*:\s*|sure[,!]?\s*|of course[,!]?\s*|certainly[,!]?\s*)",
    re.IGNORECASE,
)
_MARKDOWN_RE = re.compile(r"[*_`#>]+")
_BULLET_RE = re.compile(r"^\s*(?:[-•*]|\d+[.)])\s+", re.MULTILINE)


def sanitize(answer, max_chars=480):
    """Plain, speakable text.

    Every reply goes both into a chat bubble and into Speech/'s Piper TTS,
    which pronounces asterisks and hyphens. Truncation is on a sentence
    boundary, never mid-word: a kiosk answer that stops in the middle of a
    phone number is worse than a shorter one.
    """
    text = (answer or "").strip()
    text = _BULLET_RE.sub("", text)
    text = _MARKDOWN_RE.sub("", text)
    prev, stripped_preface = None, False
    while prev != text:  # a model may stack "Sure! Based on the facts, ..."
        prev = text
        candidate = _PREFACE_RE.sub("", text, count=1).strip()
        if not candidate:
            break  # the whole answer looked like a preface; keep what we had
        text = candidate
        stripped_preface = stripped_preface or text != prev
    text = re.sub(r"\s+", " ", text).strip()
    if stripped_preface and text:
        # Removing "Based on the facts, " leaves a lowercase sentence start.
        # Skip it when the first word is a URL or an email, where case is
        # meaningful and "Www.adishankara.ac.in" would be wrong.
        first = text.split(" ", 1)[0]
        if text[0].islower() and "." not in first and "@" not in first:
            text = text[0].upper() + text[1:]
    if len(text) <= max_chars:
        return text
    cut = text[:max_chars]
    boundary = max(cut.rfind(". "), cut.rfind("! "), cut.rfind("? "))
    if boundary > 40:
        return cut[:boundary + 1].strip()
    boundary = cut.rfind(" ")
    return (cut[:boundary] if boundary > 0 else cut).strip() + "…"


_REFUSAL_HINTS = (
    "i_dont_know", "i don't know", "i do not know", "i dont know",
    "cannot answer", "can't answer", "not in the facts", "verified facts",
    "no information", "not mentioned", "don't have enough information",
    "do not have enough information", "unable to answer",
)


def is_refusal(answer):
    """True if the model declined, however it phrased it.

    The prompt asks for the exact sentinel, and small models comply most of
    the time -- but "I don't know based on the given facts." is the same
    outcome and must not be shown to a visitor as if it were an answer, since
    it leaks the machinery and reads as a broken robot. Both map onto the
    kiosk's own fallback wording in answer.py.
    """
    low = _normalise(answer)
    if not low:
        return True
    return any(hint in low for hint in _REFUSAL_HINTS)


def too_long(answer, max_chars):
    return len(answer or "") > max_chars


# --- sentence streaming -----------------------------------------------------
# Words whose full stop does not end a sentence ("Dr. Suji", "St. Thomas").
_ABBREVIATIONS = {"dr", "mr", "mrs", "ms", "prof", "sri", "smt", "st", "vs",
                  "etc", "no", "rs", "approx", "e.g", "i.e", "a.m", "p.m"}
_END_RE = re.compile(r"[.!?]+[\"')\]]*(?=\s)")


def split_sentences(buffer):
    """Return (finished_sentences, remainder) for text still being generated.

    A boundary needs whitespace after it, so "3.5" and "www.example.com" are
    never cut and a sentence is only released once the next one has begun.
    """
    sentences, start = [], 0
    for match in _END_RE.finditer(buffer):
        head = buffer[start:match.start()].split()
        last = head[-1].lower().lstrip("(\"'") if head else ""
        if match.group().startswith(".") and (
                last in _ABBREVIATIONS
                or (len(last) == 1 and last.isalpha())        # "P. K. Suresh"
                or (last.isdigit() and len(head) == 1)):      # "1. " lists
            continue
        sentences.append(buffer[start:match.end()].strip())
        start = match.end()
    return sentences, buffer[start:]


# "I can provide more details if you are interested": the prompt forbids it,
# the small model says it anyway.
_OFFER_RE = re.compile(
    r"\bfeel free to\b|\blet me know if\b|\bif you (need|want|would like|are looking for|have) .*\b(ask|help|let me)\b"
    r"|^i can (also )?(provide|give|share|tell you) (you )?(with )?more\b", re.IGNORECASE)


def clean_general(sentence):
    """Speakable text for the general path. Gentler than sanitize(), which
    would turn "C#" into "C" and "5 > 3" into "5 3"."""
    if _OFFER_RE.search(sentence):
        return ""
    text = _BULLET_RE.sub("", sentence.strip())
    text = re.sub(r"\*+|`+|__+|^#+\s*", "", text)
    return re.sub(r"\s+", " ", text).strip()


_OUR_COLLEGE_RE = re.compile(
    r"\b(asiet|aa?d[a-z]{0,4} ?sh?[ae]n[gk]h?[ae]ra)\b(?! ?charya)"
    r"|\b(the|this|our|an) engineering college\b(?! in\b)"
    r"|\bour ((engineering|main|own) )?(college|campus|institute|institution|department|"
    r"school|building|engineering|programs?|programmes?|courses?|library|hostel|faculty|students)\b"
    r"|\b(the|this|your) (college|campus|institute|institution)\b"
    r"|\b(faculty (profiles|list)|home screen)\b"
    r"|\b(the|on|in|around) campus\b"
    r"|\bwe (do not |don't |cannot |can't |also |currently )?(have|offer|provide|host|run|operate)\b"
    r"|\b(main|academic|admin(istration)?) (building|block)\b",
    re.IGNORECASE)


_PERSON_RE = re.compile(
    r"\b(?:Dr|Prof|Professor|Mr|Mrs|Ms|Sri|Smt)\b\.?\s*"
    r"((?:[A-Z]\.\s*)*[A-Z][a-z]+(?:\s+(?:[A-Z][a-z]+|[A-Z]\b\.?))*)")
_STAFF_TOPIC_RE = re.compile(
    r"\b(departments?|hod|head of|faculty|principal|college|campus|asiet)\b", re.IGNORECASE)


def claims_about_college(sentence, query=""):
    """The general path has no facts about ASIET, so anything it says about
    this college is made up (it once invented a "School of Fine Arts", and
    once three heads of department)."""
    if _OUR_COLLEGE_RE.search(sentence):
        return True
    return bool(_PERSON_RE.search(sentence)
                and _STAFF_TOPIC_RE.search(f"{query} {sentence}"))


_HEADS_RE = re.compile(r"\b(hod|head(s|ed)?|led|in[- ]?charge)\b", re.IGNORECASE)


def names_a_head(sentence):
    """A sentence saying who heads a department. Only the kiosk's rules may say
    that: they read the faculty list, a model can pair a name with the wrong post."""
    return bool(_PERSON_RE.search(sentence) and _HEADS_RE.search(sentence)
                and re.search(r"\b(departments?|hod)\b", sentence, re.IGNORECASE))


def unknown_person(sentence, context):
    """A titled name in the reply that the facts do not contain, or None."""
    def letters(text):
        return re.sub(r"[^a-z]", "", text.lower())

    known = letters(context)
    for match in _PERSON_RE.finditer(sentence):
        if letters(match.group(1)) not in known:
            return match.group(0)
    return None


_UNIT_RE = re.compile(r"\b(School|Department|Centre|Center) of "
                      r"((?:[A-Z][A-Za-z]+|&|and)(?: (?:[A-Z][A-Za-z]+|&|and))*)")


def unknown_unit(sentence, context):
    """A school, department or centre the reply names that the facts do not,
    or None."""
    def plain(text):
        return " ".join(text.lower().replace("&", " and ").split())

    known = plain(context)
    for match in _UNIT_RE.finditer(sentence):
        kind, name = match.group(1), re.sub(r" (and|&)$", "", match.group(2))
        # Facts often say "Civil Engineering department", not "Department of".
        wanted = name if kind == "Department" else f"{kind} of {name}"
        if plain(wanted) not in known:
            return match.group(0)
    return None


# --- speaking as the college ------------------------------------------------
# The facts are written about "ASIET"; Punch is its receptionist and says "we".
# Done in code, so the small model is not asked to rewrite anything.
_VERBS = {"is": "are", "has": "have", "offers": "offer", "operates": "operate",
          "provides": "provide", "runs": "run", "awards": "award", "hosts": "host",
          "holds": "hold", "conducts": "conduct", "organises": "organise",
          "organizes": "organize"}
_COLLEGE = r"(?:ASIET|(?:[Tt]he|[Tt]his) (?:college|institute|institution))"
_VOICE = (
    (re.compile(rf"\b{_COLLEGE}(?:'s|\u2019s)"), "our"),
    # "The EEE department at ASIET has": the department has it, not "we".
    (re.compile(r"\b([Aa]t|[Oo]f|[Ff]or|[Ii]n|[Ff]rom|[Bb]y|[Ww]ith) ASIET\b(?!'s|\u2019s)"), r"\1 our college"),
    (re.compile(rf"\b{_COLLEGE} ({'|'.join(_VERBS)})\b"), lambda m: "we " + _VERBS[m.group(1)]),
    (re.compile(r"\b[Tt]he ASIET (?=[a-z])"), "our "),
)


def as_college(text):
    for pattern, replacement in _VOICE:
        text = pattern.sub(replacement, text)
    # A replacement at the start of a sentence needs its capital back.
    return re.sub(r"(^|[.!?]\s+)(we|our)\b",
                  lambda m: m.group(1) + m.group(2).capitalize(), text)


# --- what leaves the robot --------------------------------------------------
_PRIVATE_RE = (
    (_EMAIL_RE, "[email]"),
    (re.compile(r"\+?\d(?:[\s-]?\d){6,}"), "[number]"),
    (re.compile(r"\b(my name is|i am called|call me)\s+[A-Za-z]+(\s+[A-Z][a-z]+)?",
                re.IGNORECASE), r"\1 [name]"),
)


def redact(text):
    """Strip contact details and a self-introduced name from a visitor's words
    before they are sent to a model."""
    for pattern, replacement in _PRIVATE_RE:
        text = pattern.sub(replacement, text)
    return text


# --- is the sentence in the facts? ------------------------------------------
# Words that carry no fact, including the polite ones a model adds.
_PLAIN_WORDS = set("""a an the is are was were be been being has have had do does did of in at on to for
from with by and or as that this these those it its our we us you your their they them he she his her who
which what where when how can will would also yes no not there here such include includes including college
asiet campus institute institution department student students won win wins winning called located serves
serve happy inform offer offers provide provides focus focuses featuring features help helps about more than
please visit dr prof mr mrs ms sri held named known used one""".split())
_NUMBER_WORDS = {"first": "1", "1st": "1", "second": "2", "2nd": "2", "two": "2", "third": "3",
                 "3rd": "3", "three": "3", "four": "4", "five": "5", "feb": "february",
                 "jan": "january", "aug": "august", "sep": "september", "oct": "october",
                 "nov": "november", "dec": "december"}


def _fact_words(text):
    out = set()
    for word in re.findall(r"[a-z0-9]+", text.lower()):
        if word in _PLAIN_WORDS:
            continue
        word = _NUMBER_WORDS.get(word, word)
        for ending in ("ations", "ation", "ings", "ing", "ied", "ies", "ers", "ed", "es", "er",
                       "ly", "s", "e"):
            if word.endswith(ending) and len(word) - len(ending) >= 4:
                word = word[:-len(ending)]
                break
        out.add(word)
    return out


def support(sentence, facts, query=""):
    """How much of the sentence comes from a single fact, 0 to 1.

    One fact, not all of them together: the model's usual mistake is to join
    two true facts into a false sentence. The visitor's own words do not count
    for or against.
    """
    words = _fact_words(sentence) - _fact_words(query)
    if not words:
        return 1.0
    return max((len(words & _fact_words(f)) / len(words) for f in facts), default=0.0)


_EXTRA_NAMES_RE = re.compile(
    r"\b(IITs?|NITs?)\b|\b(colleges?|universit(y|ies))\b.*\b(like|such as)\b"
    r"|\b(books?|guides?)\b.*[\"\u201c][A-Z]|[\"\u201c][A-Z][^\"\u201d]{3,}[\"\u201d] by [A-Z]")


def names_extras(sentence, query=""):
    """A general answer volunteering colleges or book titles, which the small
    model makes up (it put IIT Madras in Kerala, and invented a GATE book)."""
    return bool(_EXTRA_NAMES_RE.search(sentence)
                and not re.search(r"\b(iit|nit|colleges?|universit\w+|books?|novels?)\b", query, re.IGNORECASE))


_ASKS_WHERE_RE = re.compile(r"\b(where|directions?|location|located|way to|which (floor|block|building)|how (do|can) i (get|go|reach))\b", re.IGNORECASE)
_PLACE_RE = re.compile(r"\b(floors?|blocks?|gate|near|next to|opposite|km|road|nagar|kalady|mattoor|across|routes?|via)\b", re.IGNORECASE)


def misses_where(sentence, query):
    """Asked where something is, and the sentence does not say. The model once
    answered "the labs are located in the Turing Lab"."""
    return bool(_ASKS_WHERE_RE.search(query) and not _PLACE_RE.search(sentence))
