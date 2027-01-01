# `Kiosk/ragd/` — punch-ragd, the chat service behind the rules

Answers the "Ask Punch" questions that matched no rule in `chatEngine.js`: both
questions about ASIET and general ones. No paid subscription: free cloud tiers
when online, an on-board model when not.

---

**Running it:** `npm run dev` in `punch_kiosk` starts this service and Ollama's
model by itself (`punch_kiosk/chatPlugin.js`); `PUNCH_CHAT=0` turns that off.

**Fact questions are strict (1 January 2027).** A college sentence is shown only
if at least 70% of its words come from one single retrieved fact
(`RAG_MIN_SUPPORT`), and two sentences at most. Who/when/where/how many
questions about the world are not put to the model at all
(`RAG_GENERAL_LOOKUPS=1` brings them back); common ones have fixed answers in
`punch_kiosk/src/data/generalFacts.js`. This lowers the number of made-up
answers. It does not make them impossible: a sentence can reuse a fact's words
and still join them wrongly.

## The short version

```
question
  └─ chatEngine.js: emergencies, clock, arithmetic, then rules
                      │
                      └─ no match ─► punch-ragd ─ router.py
                           campus ─► retrieve verified facts ─► model, given
                           │         only those facts ─► number check
                           general ─► model, from its own knowledge ─► checks
                                      (it can hand back with ASK_CAMPUS)
model = providers.json, tried in order: Gemini ─► Groq ─► on-board
```

Answers arrive sentence by sentence (`chunk` frames), each one checked before
it is sent, so the robot can start speaking before the model has finished.

---

## Local model only (current priority)

On Windows, double-click `run_local_test.bat`; it does the steps below.

No keys and nothing leaves the machine. Install Ollama, then:

```bash
ollama pull qwen3.5:2b
python3 tools/chat_eval.py --local qwen3.5:2b    # answers and timings
cp providers.local.example.json providers.json   # to use it in the kiosk
RAG_LLM_ENABLED=1 python3 ragd.py
```

One model serves both paths: general questions, and ASIET questions with the
retrieved facts. The search itself needs no download. Ollama does not use the
AXON's NPU; speed there has to be measured with an RKLLM build.

---

## Providers, general questions and privacy (added 2026-12-26)

```bash
cp providers.example.json providers.json     # git-ignored
export GEMINI_API_KEY=...                    # each team member makes their own
export GROQ_API_KEY=...                      # keys never go in any file in git
export RAG_LLM_ENABLED=1
python3 ragd.py --ask "why is the sky blue"
python3 tools/chat_eval.py                   # real answers and timings
```

- A provider with no key is skipped. One that rate-limits, times out or errors
  is rested and the next is tried. A reply already started is never finished by
  a different model.
- Free limits and model names change often. Check them on the provider's own
  page; they are settings, not code. The model ids in the example file have not
  been called with a real key from this repo yet.
- **What leaves the robot:** the question, up to four earlier messages and, for
  campus questions, the public facts retrieved. Email addresses, long numbers
  and "my name is ..." are removed from the visitor's words. Face identity is
  never sent. Turns that triggered the safety reply are left out. This is not a
  complete anonymiser, and Gemini's free tier may use what it is sent to improve
  Google's products. Set `RAG_PROVIDERS_FILE` to a list with only the on-board
  entry to keep everything local.
- **General answers are not verified.** There is nothing to check them against.
  The guards only stop an answer that states a number or address about ASIET.

---

## The safety argument

`punch-kiosk/src/data/chatEngine.js` opens by explaining why this project
refused an LLM in the first place:

> This is NOT a language model: it's a small rule list matched against
> asietContent.js … every answer is traceable to a verified fact, so Punch
> never invents a phone number or a deadline.

That constraint has not been relaxed, and this service is not an exception to
it. It is an attempt to keep it while answering more questions. Three
mechanisms, in order of how much they are worth:

**1. Retrieval decides whether the model runs at all.** If no chunk in the
corpus scores above `RAG_MIN_SCORE`, `answer.py` returns the fallback and the
model is never called. This is the strongest guard, because a small quantized
model given no relevant context does not say "I don't know" — it produces
something fluent and wrong.

**2. The prompt restricts the model to the retrieved facts** and asks it to
emit a refusal sentinel otherwise (`prompt.py`). Cheap, effective most of the
time, and not a guarantee — the model is not consulting the prompt when it
emits the seventh digit of a phone number.

**3. Generated answers are verified against the retrieved text**
(`guards.py`). Every phone number, email address, website, year, percentage,
currency amount and bare number in the answer must appear in the context the
model was given. If one does not, the answer is discarded and Punch says it
does not know. This is what turns "unlikely to invent a phone number" into
"cannot show one" **on the campus path**. The three mechanisms here protect
that path only; general questions are described above. It is deterministic and it is tested
(`tests/test_guards.py`).

Generation is **off by default** (`RAG_LLM_ENABLED`). A fresh checkout
retrieves and refuses. Turning it on is a deliberate act.

### What this does not guarantee

Stated plainly, because the guard above is easy to over-read:

- **Misattribution is not caught.** Every number in an answer can be present
  in the context and still be attached to the wrong thing — quoting the
  Principal's direct line as the admissions number passes every check here.
- **Wrong non-numeric facts are not caught.** "The library is open on
  Sundays" contains nothing to verify. Naming the wrong person as an HOD
  passes.
- **Stale content is not caught.** This service is exactly as current as
  `asietContent.js`, which was fetched 2026-06-24. A confidently wrong answer
  from stale-but-verified content is still a wrong answer.
- **Temporal questions are not handled.** punch-ragd has no notion of today's
  date. Event chunks carry their date in the text, but nothing stops a model
  from presenting a past event as upcoming. "What's on this week?" is the rule
  engine's job — `chatEngine.js`'s `events` rule filters `getCarouselSlides`
  against the live clock, which is exactly why it should keep answering that
  question and this service should not.
- **Nothing here has run on the robot's hardware.** No latency number in this
  repo is measured; see "Open items" below and `tools/benchmark.py`.

If the team wants a stronger claim than "no invented numbers", the honest next
step is a reviewed answer log — not a tighter prompt.

---

## Running it

Nothing in this section needs a model download, a GPU, or the board.

```bash
cd Kiosk/ragd

# 1. Does ingestion work? (needs node — the repo already needs it for the kiosk)
python3 ragd.py --selftest

# 2. Build the index
python3 tools/build_index.py --report

# 3. Ask something, with the mock model
python3 ragd.py --mock --ask "where is the library"

# 4. Run the tests (standard library only)
python3 tests/run_all.py

# 5. Serve
python3 ragd.py --mock
```

`--report` in step 2 is the one to read: it scores the questions the kiosk
itself puts on the home screen, plus deliberately off-topic ones, against
`RAG_MIN_SCORE`. On-topic questions should sit clearly above the threshold and
off-topic ones clearly below. If those two ranges overlap, the refusal gate is
not separating anything and the threshold needs work **before** generation is
switched on.

### With a real model

```bash
# llama.cpp
llama-server -m qwen2.5-1.5b-instruct-q4_k_m.gguf --host 127.0.0.1 --port 8080 -c 2048
export RAG_LLM_ENABLED=1
export RAG_EMBEDDER=sentence-transformers
python3 tools/build_index.py --report      # rebuild: the embedder changed
python3 ragd.py --ask "who is the head of the CSE department"

# ollama — same, with:
#   RAG_LLM_BASE_URL=http://127.0.0.1:11434
#   RAG_LLM_MODEL=qwen2.5:1.5b-instruct-q4_K_M
```

`llm_client.py` speaks the OpenAI `/v1/chat/completions` shape that both
expose, so switching runtimes is one environment variable, not a code change.
That matters while §8 item 11 is unresolved.

**Changing `RAG_EMBEDDER` invalidates the index.** `index.py` refuses to load
an index built by a different embedder rather than returning meaningless
similarity scores — that failure would silently defeat the `min_score` gate,
which is the one failure this design cannot tolerate quietly.

---

## Deployment

Four files, matching the pattern of the other three services on the board:

| File | What it does |
|---|---|
| `punch-ragd.service` | the service. `Type=notify`, watchdog, localhost-only, `Nice=10` so Emotion/'s face detection wins under contention |
| `punch-ragd-reindex.service` | one-shot index rebuild |
| `punch-ragd-reindex.timer` | runs the rebuild daily at 04:30 — the "auto-updating knowledge base" from §5 |
| `punch-ragd-cloud.conf` | opt-in: lifts the localhost-only network rule so cloud providers can be reached, and loads the API keys from `/etc/punch/ragd.env` |

```bash
sudo cp punch-ragd.service punch-ragd-reindex.{service,timer} /etc/systemd/system/
sudo systemctl enable --now punch-ragd punch-ragd-reindex.timer
```

The service starts and serves even when the index is missing or was built by a
different embedder — it answers everything with the fallback and logs why. A
kiosk with a degraded chat is a working kiosk; a crash-looping unit takes the
Ask Punch panel down with it, and the rule engine never needed this service.

---

## Kiosk wiring

`punch-kiosk/src/data/ragClient.js` connects to `ws://127.0.0.1:8767` and is
**disabled unless `VITE_RAG_WS_URL` is set at build time**. A kiosk built
without it behaves exactly as it did before this folder existed.

```bash
VITE_RAG_WS_URL=ws://127.0.0.1:8767 npm run build
```

`chatEngine.js` now returns `matched` alongside `reply` and `context`;
`ChatFrame.jsx` consults punch-ragd only when `matched` is false.

---

## Configuration

Everything is `RAG_*` environment variables (`config.py`), same convention as
`Emotion/`, `Speech/` and `greetingd/`. The ones that matter:

| Variable | Default | Notes |
|---|---|---|
| `RAG_LLM_ENABLED` | `0` | **off**. Retrieval runs, generation does not. |
| `RAG_MIN_SCORE` | per-embedder | the refusal gate: `0.12` for `hashing` (measured), `0.35` for `sentence-transformers` (a placeholder, not measured). Re-tune with `build_index.py --report`. |
| `RAG_EMBEDDER` | `hashing` | `sentence-transformers` on the board. |
| `RAG_REQUIRE_GROUNDED_NUMBERS` | `1` | turning this off removes mechanism 3 above. |
| `RAG_LLM_BASE_URL` | `http://127.0.0.1:8080` | llama.cpp; Ollama is `:11434`. |
| `RAG_TOP_K` | `4` | more context measurably hurts a 1.5B model. |
| `RAG_PROVIDERS_FILE` | `providers.json` here | without the file, only `RAG_LLM_BASE_URL` is used. |
| `RAG_GENERAL_ENABLED` | `1` | `0` answers campus questions only. Needs `RAG_LLM_ENABLED=1` either way. |
| `RAG_LOG_LEVEL` | `INFO` | question text is logged at `DEBUG` only — a public kiosk should not keep a transcript by default. |

---

## Design decisions

**No FAISS or Chroma.** A few hundred chunks is a brute-force dot product in
well under a millisecond. An ANN library buys nothing measurable at this size
and costs a compiled aarch64 dependency and an on-disk format this project
does not control. `index.py`'s `search()` is the only thing `retriever.py`
touches, so swapping it later is contained.

**No web scraper.** §5 describes the knowledge base as "asietContent.js + the
official site". A nightly crawler would pull in whatever the site says that
day — stale pages, drafts, unverified figures — and this service would quote
all of it in Punch's voice. `asietContent.js`'s own header records the
opposite discipline: *"Anything not publicly verifiable on the site … is
deliberately left out rather than guessed."* Adding a source stays a human
act: drop reviewed text into `data/sources/`. An honest crawler needs a review
queue between fetch and index, and that is separate work.

**Ingestion shells out to node.** `asietContent.js` is an ES module and the
single source of truth. Re-parsing it with a Python regex, or keeping a second
copy of the same facts, is how the index quietly ends up disagreeing with what
the panels on screen say. Letting node import it makes that impossible.

**Two embedders, hashing by default.** The default is pure Python so a fresh
checkout and the whole test suite work with nothing installed, and it is a
*floor*: retrieval with it is lexical only, so it refuses more than the real
model would and never answers more. Use `sentence-transformers` on the board.

It is hashed **TF-IDF fitted on the corpus**, not plain term frequency, and it
drops query words the corpus does not contain. Both of those are load-bearing,
and both were added after measurement rather than on principle: with plain TF,
"Who is the HOD of CSE?" ranked an events chunk above the CSE head-of-department
chunk; without the vocabulary check, "How do I fix my wifi?" scored 0.160
against the hostels chunk on pure hash collisions — higher than several
legitimate questions scored against their correct answers. A refusal gate
cannot work when the noise is louder than the signal. Even fixed, the margin
is not wide (on-topic 0.148–0.538, off-topic 0.000–0.107 on the current
corpus), which is one more reason this is the fallback and not the plan.

**Structure-aware chunks, not a sliding window.** The content is structured; a
window would cut a phone number away from the label saying what it is for.
Structured chunks also carry a real citation instead of "page 3".

**No streaming.** Tokens cannot be shown before `guards.py` has seen the whole
answer — streaming would put an unverified number on screen and then take it
back.

---

## Open items

1. **§8 item 11 is still open.** Whether AXON can run this alongside
   continuous face detection is unmeasured. `tools/benchmark.py` is the
   harness; run it twice, with `emotion.service` stopped and running, and put
   the numbers in `Kiosk/notes.md` with the board and the quant. It prints no
   verdict on purpose.
2. **`RAG_MIN_SCORE` is a starting value, not a tuned one.** 0.28 was chosen
   against the hashing embedder. Re-tune with `--report` on
   `sentence-transformers` before enabling generation.
3. **No model has been chosen.** Qwen2.5-1.5B-Instruct (Apache-2.0) is the
   config default because it is permissively licensed and widely available in
   4-bit GGUF — not because it was compared against Phi-3.5-mini or Gemma-2-2b
   on this corpus. Note that Gemma's licence is not OSI-style; read it before
   picking it for a public deployment.
4. **Nothing here has been run on hardware**, same status as `Emotion/`,
   `Speech/` and `Navigation/`. The tests are real; they are not evidence
   about the board.
5. **Storage.** A 4-bit 1.5B model is roughly 1GB, plus ~90MB for the
   embedder. AXON has 32GB total, already shared with the OS and the RKNN
   models. Check free space before pulling several models to compare.
6. **The corpus is only as current as `asietContent.js`** (fetched
   2026-06-24). The timer rebuilds the index from that file; it does not
   refresh the file.
