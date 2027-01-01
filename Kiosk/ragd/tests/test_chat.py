"""router.py, providers.py and the streamed/general paths of answer.py.

The provider tests run a real HTTP server on localhost that behaves like a
model API, including the ways one fails: rate limit, hang, cut-off stream.
"""

import json
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import guards
from answer import (AnswerEngine, GENERAL_FALLBACK, R_MODEL_ERROR, R_OK,
                    R_UNGROUNDED)
from config import Config
from llm_client import LLMError
from prompt import ASK_CAMPUS, GENERAL_SYSTEM_PROMPT
from providers import ProviderChain, ProviderClient, load_chain
from router import CAMPUS, GENERAL, Router
from test_answer import CORPUS
from embedder import HashingEmbedder
from index import VectorIndex
from retriever import Retriever


class Script:
    """A model that streams the given pieces and records what it was sent."""

    def __init__(self, *replies, fail_after=None):
        self.replies, self.fail_after, self.seen = list(replies), fail_after, []

    def stream(self, messages):
        self.seen.append(messages)
        reply = self.replies.pop(0) if len(self.replies) > 1 else self.replies[0]
        for i, ch in enumerate(reply):
            if self.fail_after is not None and i >= self.fail_after:
                raise LLMError("dropped")
            yield ch


def _engine(llm, **overrides):
    settings = dict(embedder="hashing", min_score=0.15, top_k=3,
                    llm_enabled=True, max_reply_chars=480)
    settings.update(overrides)
    config = Config(**settings)
    embedder = HashingEmbedder(config.hashing_dim)
    index = VectorIndex.build(CORPUS, embedder)
    return AnswerEngine(Retriever(index, embedder, config), llm, config)


# --- router -----------------------------------------------------------------

def test_router_keeps_our_own_names_off_the_general_path():
    r = Router()
    for q in ("what is medinova", "what is hinton lab", "is there a power backup",
              "who is the student welfare convener", "did any student win in karate"):
        assert r.classify(q)[0] == CAMPUS, q
    for q in ("what is a hackathon", "how do solar panels work", "what is a patent"):
        assert r.classify(q)[0] == GENERAL, q


def test_router_separates_college_and_general_questions():
    r = Router("Dr. Suji Pramila heads Computer Science")
    for q in ("Who is Suji Pramila?", "Where is the toilet?",
              "Do you have mechanical engineering here?"):
        assert r.classify(q)[0] == CAMPUS, q
    for q in ("Why is the sky blue?", "What is machine learning?",
              "What is mechanical engineering?", "Who is the president of India?"):
        assert r.classify(q)[0] == GENERAL, q


def test_router_follow_up_takes_the_previous_route():
    r = Router()
    route, query = r.classify("what about its labs", ["tell me about the CSE department"])
    assert route == CAMPUS and "CSE" in query
    assert r.classify("what about its moons", ["tell me about Saturn"])[0] == GENERAL


# --- sentences --------------------------------------------------------------

def test_sentences_are_not_cut_at_titles_initials_or_decimals():
    done, rest = guards.split_sentences(
        "Ask Dr. P. K. Suresh about the 3.5 year plan. Then ")
    assert done == ["Ask Dr. P. K. Suresh about the 3.5 year plan."]
    assert rest.strip() == "Then"


def test_redaction_removes_contact_details_and_names():
    text = guards.redact("my name is Asha, mail asha@x.com or call +91 98765 43210")
    assert "Asha" not in text and "@" not in text and "98765" not in text


# --- answer engine ----------------------------------------------------------

def test_general_question_is_answered_and_streamed():
    heard = []
    llm = Script("Sunlight scatters in the air. Blue light scatters the most.")
    ans = _engine(llm).answer("why is the sky blue", on_sentence=heard.append)
    assert ans.route == GENERAL and ans.reason == R_OK and not ans.grounded
    assert heard == ["Sunlight scatters in the air.",
                     "Blue light scatters the most."]
    assert llm.seen[0][0]["content"] == GENERAL_SYSTEM_PROMPT


def test_a_loosely_written_hand_back_is_never_spoken():
    heard = []
    llm = Script("Rainbows come from sunlight in raindrops. Let me ask CAMPUS for more.")
    ans = _engine(llm).answer("how is a rainbow formed", on_sentence=heard.append)
    assert "CAMPUS" not in ans.reply and not any("CAMPUS" in s for s in heard)


def test_talk_of_the_fact_list_is_treated_as_a_refusal():
    llm = Script("I don't have information about a swimming pool in the verified facts.")
    ans = _engine(llm).answer("is there a swimming pool")
    assert "verified" not in ans.reply


def test_model_can_hand_a_question_back_to_the_campus_path():
    heard = []
    llm = Script(ASK_CAMPUS, "The library has digital sections and e-journals.")
    ans = _engine(llm).answer("tell me about the reference e-resources",
                              on_sentence=heard.append)
    assert ans.route == CAMPUS and ans.grounded
    assert not any(ASK_CAMPUS in s for s in heard)


def test_invented_college_number_is_never_spoken_on_the_general_path():
    heard = []
    ans = _engine(Script("ASIET was founded in 1987 by a king.")).answer(
        "tell me a story", on_sentence=heard.append)
    # Handed to the facts-only path, which cannot support it either.
    assert heard == [] and ans.route == CAMPUS and not ans.grounded
    assert "1987" not in ans.reply


def test_invented_school_is_never_spoken():
    for query, said in (
            ("No I'm in the art", "You are likely referring to the School of Fine Arts at ASIET."),
            ("Where does the School of Fine Arts asset",
             "The School of Fine Arts is on the 1st floor of the main building."),
            ("where is the college located", "The School of Fine Arts is in Kalady.")):
        heard = []
        ans = _engine(Script(said)).answer(query, on_sentence=heard.append)
        assert heard == [] and "Fine Arts" not in ans.reply, (query, ans.reply)


def test_campus_answer_stops_before_an_ungrounded_sentence():
    heard = []
    llm = Script("The college is at Kalady. Call us on 0484-9999999 today.")
    ans = _engine(llm).answer("where is the college located", on_sentence=heard.append)
    assert heard == ["We are at Kalady."]
    assert "9999999" not in ans.reply


def test_short_opener_is_not_spoken_before_a_refusal():
    heard = []
    ans = _engine(Script("Sure! I don't know, that's not in the facts.")).answer(
        "where is the library", on_sentence=heard.append)
    assert heard == [] and not ans.grounded


def test_no_model_reachable_gives_an_honest_reply():
    ans = _engine(Script("anything", fail_after=0)).answer("why is the sky blue")
    assert ans.reason == R_MODEL_ERROR and ans.reply == GENERAL_FALLBACK


def test_history_reaches_the_model_without_private_details():
    llm = Script("It has many moons around it.")
    _engine(llm, general_lookups=True).answer("how many moons does it have", history=[
        {"role": "user", "text": "my name is Asha, tell me about Saturn"},
        {"role": "assistant", "text": "Saturn is a ringed planet."}])
    sent = json.dumps(llm.seen[0])
    assert "Saturn is a ringed planet." in sent and "Asha" not in sent


# --- providers over real HTTP ----------------------------------------------

class _Api(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_POST(self):
        self.rfile.read(int(self.headers["Content-Length"]))
        mode = self.path.split("/")[1]
        self.server.hits.append(mode)
        if mode == "limited":
            self.send_response(429)
            self.send_header("Retry-After", "120")
            self.end_headers()
            return
        if mode == "hang":
            time.sleep(1.0)
            return
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.end_headers()
        for word in ("Hello ", "there."):
            event = {"choices": [{"delta": {"content": word}}]}
            self.wfile.write(f"data: {json.dumps(event)}\n\n".encode())
            self.wfile.flush()
            if mode == "cut":
                return
        self.wfile.write(b"data: [DONE]\n\n")


def _with_api(run):
    server = ThreadingHTTPServer(("127.0.0.1", 0), _Api)
    server.daemon_threads = True
    server.hits = []
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        def client(mode):
            return ProviderClient(mode, f"http://127.0.0.1:{server.server_port}/{mode}",
                                  "m", timeout_s=0.3)
        run(client, server.hits)
    finally:
        server.shutdown()
        server.server_close()


def test_rate_limited_and_hanging_providers_fail_over_and_rest():
    def run(client, hits):
        chain = ProviderChain([client("limited"), client("hang"), client("ok")])
        assert chain.complete([]) == "Hello there."
        assert chain.last_used == "ok" and hits == ["limited", "hang", "ok"]
        chain.complete([])
        assert hits[3:] == ["ok"], "failed providers should be resting"
    _with_api(run)


def test_cut_off_stream_is_not_continued_by_another_model():
    def run(client, hits):
        chain = ProviderChain([client("cut"), client("ok")])
        got = []
        try:
            for piece in chain.stream([]):
                got.append(piece)
        except LLMError:
            pass
        else:
            raise AssertionError("expected the cut to be reported")
        assert got == ["Hello "] and hits == ["cut"]
    _with_api(run)


def test_provider_without_its_key_is_skipped():
    import os
    import tempfile
    entries = [{"name": "cloud", "base_url": "http://x", "model": "m",
                "api_key_env": "PUNCH_TEST_UNSET_KEY"},
               {"name": "local", "base_url": "http://y", "model": "m"}]
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as fh:
        json.dump(entries, fh)
    try:
        chain = load_chain(Config(providers_file=fh.name))
        assert [p.name for p in chain.providers] == ["local"]
    finally:
        os.unlink(fh.name)


def test_invented_heads_of_department_are_never_spoken():
    said = ("The Electrical and Computer Science departments are led by "
            "Dr. Suresh K and Dr. Ramesh P respectively.")
    for query in ("I also want to know electrical as well as artificial intelligence",
                  "who is the head of the electrical department"):
        heard = []
        ans = _engine(Script(said)).answer(query, on_sentence=heard.append)
        assert not any("Ramesh" in s for s in heard) and "Ramesh" not in ans.reply, (query, ans.reply)


def test_model_never_says_who_heads_a_department():
    sentence = ("The Electrical and Electronics Engineering department is headed by Dr. Suresh Kumar, "
                "while the Artificial Intelligence department is led by Dr. Anand Kumar.")
    assert guards.unknown_person(sentence, "Dr. Sreena Sreekumar heads EEE.")
    assert guards.names_a_head(sentence)
    assert guards.names_a_head("The Civil department is headed by Dr. Sreena Sreekumar.")
    assert not guards.names_a_head("Dr. M. S. Murali is the Principal.")


def test_general_path_cannot_give_anyone_a_job_at_this_college():
    assert guards.claims_about_college("Ravi Eskumar is a distinguished professor at the college.")
    assert guards.claims_about_college("You can find his profile under Faculty Profiles on the home screen.")
    assert not guards.claims_about_college("The sky looks blue because air scatters blue light more.")


def test_college_answers_speak_as_we():
    said = "ASIET has two hostels. The college's library is at ASIET. The institute offers MCA."
    assert guards.as_college(said) == "We have two hostels. Our library is at our college. We offer MCA."
    assert guards.as_college("Sree Sankara College is in Kalady.") == "Sree Sankara College is in Kalady."
    heard = []
    ans = _engine(Script("The college is at Kalady.")).answer("where is the college located", on_sentence=heard.append)
    assert heard == ["We are at Kalady."] and ans.reply == "We are at Kalady.", (heard, ans.reply)


def test_world_facts_are_not_guessed():
    from answer import LOOKUP_REPLY
    from router import is_lookup
    llm = Script("The Ramayana was written by King Sundara Koniga.")
    assert _engine(llm).answer("who wrote the ramayana").reply == LOOKUP_REPLY
    assert not llm.seen             # the model was never asked
    for q in ("what is the currency of japan", "how many bones are there", "when did titanic sink"):
        assert is_lookup(q), q
    for q in ("why is the sky blue", "what is an algorithm", "which is better, Java or Python?",
              "where can i learn coding", "how do i prepare for an interview"):
        assert not is_lookup(q), q
