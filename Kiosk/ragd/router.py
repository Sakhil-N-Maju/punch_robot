"""Campus question or general question?

Only questions that no rule in chatEngine.js matched reach this. The two
paths carry different safety rules, so the decision matters:

  campus   answered ONLY from retrieved, verified ASIET facts
  general  answered from the model's own knowledge, never about ASIET

When in doubt this leans to "campus": the worst case there is an honest "I
don't know", while the worst case on the general path is an invented fact
about the college. prompt.py adds a second net (the model can hand a question
back with ASK_CAMPUS), and guards.py a third.
"""

import re

CAMPUS = "campus"
GENERAL = "general"

_STRONG = re.compile(
    r"\b(asiet|aa?d[a-z]{0,4} ?s(?:h|ree )?[ae]n[gk]h?[ae]ra|kalady|college|campus|hod|principal|faculty|"
    r"professor|hostel|canteen|placements?|admissions?|ktu|naac|iedc|fab ?lab|"
    r"tbi|etlab|grievance|you offer|hostel warden|college bus|bus routes?|bus(es)? (from|to)|"
    r"student branch)\b"
)

# "mechanical engineering" alone is a general topic; with one of these words
# it is a question about our department.
_DEPARTMENT = re.compile(
    r"\b(civil|mechanical|electrical|electronics|biomedical|computer "
    r"(science|applications)|cse|ece|eee|mca|mba|ai ?& ?ds|data science|"
    r"artificial intelligence|robotics)\b"
)
_DEPARTMENT_CUE = re.compile(
    r"\b(department|dept|branch|labs?|intake|seats?|course|who teaches|"
    r"who heads|you have|do you|here)\b"
)

# "clubs students can join", and a bare "what about ECE?" with no history.
_STUDENT_LIFE = re.compile(r"\b(clubs?|societies|chapters?)\b.*\b(students?|join)\b|"
                           r"\b(students?|i|we) (can )?join\b")
_BARE_DEPARTMENT = re.compile(
    r"^(and |what about |how about )?(the )?(cse|ece|eee|mca|mba|ai ?& ?ds)\b( \w+)?\??$")

# Names only this college uses. Sent down the general path, the model would
# make up a meaning for them.
_OUR_NAMES = re.compile(
    r"\b(medinova|vidyuth|asa+d sena|bho+mi?thra|bhumi|unnat bharat|sevana|mechanicus|manavya|"
    r"samavarthana|horiba|hospex|tink ?-?her|tinker ?hub|cerebromark|shankarini|vedanta ?yatra|"
    r"sign ?2 ?sound|threads ?'?2\d|access ?'?2\d|vaani|(hinton|turing|hamilton|flare|arise|si) lab|"
    r"codex|trs|bmesi|nptel|e-?grantz|ashwamedha|prayag|advaiya)\b"
)
# Ordinary words that are about us when asked this way.
_OUR_TOPIC = re.compile(
    r"\b(power backup|solar|generators?|coordinators?|conveners?|mous?|add[- ]?on courses?|"
    r"value added|patents?|funded|grants?|projects?|hackathons?|achievements?|awards?|"
    r"research|conferences?|vedanta|shankara app|prizes?|karate|volley ?ball|meity|union|council|committee|cells?|counsell?or|laundry|print\w*|"
    r"photocopy|xerox)\b"
)
_OUR_CUE = re.compile(
    r"\b(here|you|your|students?|department|any|is there|are there|who is the|who (does|works|gave)|which|held|did|won|win|"
    r"available|this year|latest|recent)\b"
)

# Questions about the building the visitor is standing in.
_PLACE = re.compile(
    r"\b(where (is|are|can i|do i)|is there|are there|do you have|can i get|"
    r"how do i (get|reach))\b.*\b(library|toilets?|washrooms?|restrooms?|"
    r"bathrooms?|parking|office|labs?|hall|auditorium|atm|bank|cafeteria|"
    r"coffee|tea|food|water|swimming pool|pool|gym|ground|classrooms?|"
    r"reception|wi-?fi|lift|stairs|seminar|block|clinic|store|transport|bus|"
    r"courses?|scholarships?)\b"
)

_FOLLOWUP = re.compile(r"^(and|what about|how about|also)\b|\b(it|its|that|they|them|their|he|she|his|her|there)\b")


def _words(text):
    return re.findall(r"[a-z0-9&]+", text.lower())


# "Who invented ...", "how many ...", "capital of ...": a name, date or number
# that is either right or wrong. Opinions and "where can I learn" are not.
_LOOKUP = re.compile(
    r"^((so|and|ok|okay|then|but|please|tell me|do you know|can you tell me)[ ,]+)*"
    r"(who('s| is| was| are| were| has| have|se)?\b|when\b|where (is|was|are|were|did)\b|which\b"
    r"|how (many|much|old|tall|far|big|high|deep|large|heavy)\b|(in )?what (year|date|country|city|state|number)\b"
    r"|what('s| is| was| are| were) the (name|capital|currency|population|height|distance|length|area|date|year"
    r"|largest|biggest|smallest|highest|tallest|longest|oldest|fastest|first|last|latest|current|national|state"
    r"|boiling|melting|freezing|speed|value|score|record|birthday)\b)")
_NOT_LOOKUP = re.compile(r"\b(better|best for|should i|can i|do i|would you|do you|are you|prefer|recommend|suggest)\b")


def is_lookup(query):
    q = query.lower().strip()
    return bool(_LOOKUP.search(q)) and not _NOT_LOOKUP.search(q)


class Router:
    def __init__(self, known_text=""):
        # Adjacent word pairs from the faculty and leadership chunks, so that
        # "who is Suji Pramila" is recognised without a title.
        words = _words(known_text)
        self._name_pairs = {(a, b) for a, b in zip(words, words[1:])
                            if len(a) > 2 and len(b) > 2}

    def _direct(self, query):
        q = query.lower()
        if (_STRONG.search(q) or _PLACE.search(q) or _STUDENT_LIFE.search(q)
                or _BARE_DEPARTMENT.search(q)):
            return True
        if _DEPARTMENT.search(q) and _DEPARTMENT_CUE.search(q):
            return True
        if _OUR_NAMES.search(q) or (_OUR_TOPIC.search(q) and _OUR_CUE.search(q)):
            return True
        m = re.search(r"\bwho is (?:dr|prof|mr|mrs|ms)?\.? ?([a-z]+) ([a-z]+)", q)
        return bool(m and (m.group(1), m.group(2)) in self._name_pairs
                    and m.group(1) not in ("the", "a", "an"))

    def classify(self, query, previous_questions=()):
        """Return (route, retrieval_query).

        A short follow-up ("what about its labs?") takes the route of the
        question before it, and retrieval sees both questions together.
        """
        if self._direct(query):
            return CAMPUS, query
        q = query.lower().strip()
        if previous_questions and len(_words(q)) <= 7 and _FOLLOWUP.search(q):
            last = previous_questions[-1]
            if self._direct(last):
                return CAMPUS, f"{last} {query}"
        return GENERAL, query
