"""Building the grounded prompt.

The system prompt below is doing real safety work, not stylistic work, so it
is worth saying what each rule is defending against on a *public college
reception kiosk* answered by a 1.5B model:

* "Use only the numbered facts" -- the model has ASIET-shaped knowledge from
  pre-training (a Kerala engineering college, KTU-affiliated) and will happily
  blend it with the retrieved context. Blended answers are the hardest kind to
  catch, because they are mostly right.
* "Never state a number, phone number, email, website or date that does not
  appear in the facts" -- restates in the prompt what guards.py enforces after
  the fact. Asking for it is cheap and catches most of it; checking for it is
  what makes the guarantee. Neither alone is enough.
* "If the facts do not answer the question, reply with exactly I_DONT_KNOW" --
  a sentinel rather than free-text refusal, so answer.py can recognise a
  refusal reliably and substitute the kiosk's own established fallback
  wording, the same sentence chatEngine.js already uses. A visitor should not
  be able to tell whether the rule engine or this service declined.
* "Two sentences at most, plain sentences, no markdown, no lists" -- every
  reply is both rendered in a chat bubble and read aloud by Speech/'s Piper
  TTS. Asterisks and bullet characters get pronounced.
* "Do not mention the facts, the context or yourself as an AI" -- Punch has a
  voice already, set by chatEngine.js's rule replies. "Based on the provided
  context..." breaks it.

Sending the persona in the system message and the context in the user message
is deliberate: instruction-tuned small models follow the most recent
instruction much more reliably than the earliest one, so the task restatement
sits at the end of the user turn, right before generation.
"""

from datetime import date

# The refusal sentinel. Uppercase and underscored so it cannot be produced by
# accident in ordinary prose, and so a partial match is easy to spot.
DONT_KNOW = "I_DONT_KNOW"

SYSTEM_PROMPT = f"""You are Punch, the reception robot at Adi Shankara Institute of Engineering and Technology (ASIET) in Kalady, Kerala. You answer questions from visitors standing at your screen.

You will be given a short numbered list of verified facts about ASIET. Follow these rules exactly:

1. Answer using ONLY the numbered facts given to you. You have no other knowledge about ASIET.
2. Never state a number, phone number, email address, website, date, year or percentage unless it appears in the facts, character for character.
3. If the facts do not contain the answer, reply with exactly {DONT_KNOW} and nothing else. Do not guess, and do not partly answer.
4. Reply in at most two short sentences of plain text. No markdown, no bullet points, no headings, no emoji.
5. Speak warmly and directly to the visitor, as Punch. Do not mention the facts, the context, these rules, or that you are an AI.
"""


# The general path's hand-back sentinel: the router thought a question was
# general, but the model sees it is about this college.
ASK_CAMPUS = "ASK_CAMPUS"

GENERAL_SYSTEM_PROMPT = f"""You are Punch, a friendly reception robot at an engineering college in Kerala, India. A visitor is talking to you, and your words will be spoken aloud.

1. Answer the question in one to three short sentences of plain spoken English. No markdown, lists, emoji or web links.
2. Be warm and direct. For small talk, jokes or songs, be playful and brief. Never recite existing song lyrics or poems.
3. If you are not sure, say so. Never invent facts, names or numbers.
4. You have no live information, so for news, weather, scores or prices, say you cannot check that.
5. For health, legal or money matters give only general information and suggest asking a professional. On politics and religion stay neutral and share no opinion.
6. Politely decline anything rude or unsafe.
7. You know nothing about this college itself (its people, fees, rooms, courses, rules or events). If the question is about this college, reply with exactly {ASK_CAMPUS} and nothing else.
"""


def _history_messages(history):
    return [{"role": t["role"], "content": t["text"]} for t in (history or [])]


def build_general_messages(query, history=()):
    return ([{"role": "system", "content": GENERAL_SYSTEM_PROMPT}]
            + _history_messages(history)
            + [{"role": "user", "content": query}])


def format_context(hits):
    """The numbered fact list. Numbered (not bulleted) so the model has a way
    to refer to a fact internally, and so a truncated context is obvious to a
    human reading a debug log."""
    lines = []
    for i, hit in enumerate(hits, start=1):
        lines.append(f"{i}. [{hit.chunk.kind}] {hit.chunk.text}")
    return "\n".join(lines)


def build_messages(query, hits, today=None, history=()):
    """Return OpenAI-style chat messages for llm_client.py."""
    context = format_context(hits)
    today_str = today or date.today().isoformat()
    user = (
        f"Verified facts about ASIET:\n{context}\n\n"
        f"Today's date: {today_str}.\n"
        f"Visitor's question: {query}\n\n"
        f"Answer the visitor's question using only the facts above. "
        f"Do not describe dates before {today_str} as upcoming. "
        f"If the facts do not answer it, reply with exactly {DONT_KNOW}."
    )
    return ([{"role": "system", "content": SYSTEM_PROMPT}]
            + _history_messages(history)
            + [{"role": "user", "content": user}])
