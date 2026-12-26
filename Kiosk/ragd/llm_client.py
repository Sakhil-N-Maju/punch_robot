"""Talking to a locally-served small language model over HTTP.

Speaks the OpenAI ``/v1/chat/completions`` shape, which llama.cpp's
``llama-server`` and Ollama both expose, rather than either project's native
API. ARCHITECTURE.md section 8 item 11 has not been settled -- AXON has not
been benchmarked, and the fallback is a spare Raspberry Pi 5 -- so the runtime
choice has to stay a one-line change (``RAG_LLM_BASE_URL``) instead of a port.
Anything else with that endpoint shape (vLLM, LM Studio, a llamafile) also
works without a code change.

**stdlib urllib, not requests.** This adds no dependency at all to the
generation path, which matters because the interesting deployment question is
whether AXON can hold this alongside continuous face detection; every avoided
package is one less thing to build for aarch64. The request is small and
synchronous and the timeout is short, so nothing here needs a session pool.

**No retries.** A visitor is standing at the kiosk. A failed or slow
generation should fall through to the honest fallback answer immediately, not
after three attempts -- see answer.py, which treats every exception from here
as "refuse", never as "answer anyway".

``MockLLMClient`` is the ``--mock`` path. It is deliberately extractive: it
returns the first retrieved fact, unchanged. That makes the mock useful for
exercising the real guard rails (the answer it produces genuinely is grounded
in the context, so guards.py passes it), and it means ``ragd.py --mock``
demonstrates the whole pipeline on a laptop with no model at all.
"""

import json
import urllib.error
import urllib.request


class LLMError(RuntimeError):
    pass


class LlamaHTTPClient:
    """OpenAI-compatible chat client for a local server."""

    def __init__(self, base_url, model, max_tokens=160, temperature=0.0,
                 timeout_s=12.0):
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.max_tokens = int(max_tokens)
        # 0.0 by default. Sampling variety is a feature for a chat assistant
        # and a liability for a kiosk: the same question asked twice at a
        # reception desk should give the same answer, and greedy decoding is
        # also the least likely to wander off the retrieved context.
        self.temperature = float(temperature)
        self.timeout_s = float(timeout_s)

    @property
    def endpoint(self):
        return f"{self.base_url}/v1/chat/completions"

    def complete(self, messages):
        payload = {
            "model": self.model,
            "messages": messages,
            "max_tokens": self.max_tokens,
            "temperature": self.temperature,
            "stream": False,
        }
        data = json.dumps(payload).encode("utf-8")
        req = urllib.request.Request(
            self.endpoint, data=data,
            headers={"Content-Type": "application/json"}, method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=self.timeout_s) as resp:
                body = json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            detail = ""
            try:
                detail = exc.read().decode("utf-8")[:300]
            except Exception:  # noqa: BLE001 - best-effort detail only
                pass
            raise LLMError(f"HTTP {exc.code} from {self.endpoint}: {detail}")
        except urllib.error.URLError as exc:
            raise LLMError(
                f"cannot reach the model server at {self.base_url} "
                f"({exc.reason}). Is llama-server / ollama running?"
            )
        except (TimeoutError, OSError) as exc:
            raise LLMError(f"model server timed out or failed: {exc}")
        except json.JSONDecodeError as exc:
            raise LLMError(f"model server returned non-JSON: {exc}")
        return self._extract(body)

    @staticmethod
    def _extract(body):
        try:
            content = body["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError):
            raise LLMError(f"unexpected response shape: {str(body)[:300]}")
        if not isinstance(content, str):
            raise LLMError("response content was not a string")
        return content.strip()

    def health(self):
        """True if something is listening and answering. Used by ragd.py at
        startup to log a clear warning instead of failing on the first
        visitor's question."""
        try:
            req = urllib.request.Request(f"{self.base_url}/v1/models")
            with urllib.request.urlopen(req, timeout=3.0):
                return True
        except Exception:  # noqa: BLE001 - any failure means "not ready"
            return False


class MockLLMClient:
    """Extractive stand-in: echoes the first retrieved fact.

    Not random, not scripted per-question -- see the module docstring. It
    passes guards.py for the same reason a good real answer does, which is
    what makes the mock worth having.
    """

    model = "mock"

    def stream(self, messages):
        """The same reply as complete(), a few words at a time."""
        words = self.complete(messages).split(" ")
        for i in range(0, len(words), 3):
            yield " ".join(words[i:i + 3]) + (" " if i + 3 < len(words) else "")

    def __init__(self, reply=None):
        self._forced = reply
        self.calls = []

    def complete(self, messages):
        self.calls.append(messages)
        if self._forced is not None:
            return self._forced
        user = messages[-1]["content"]
        for line in user.splitlines():
            line = line.strip()
            if line.startswith("1. "):
                fact = line[3:]
                if fact.startswith("["):  # strip the [kind] label
                    fact = fact.split("]", 1)[-1].strip()
                return fact
        from prompt import DONT_KNOW, GENERAL_SYSTEM_PROMPT
        if messages[0]["content"] == GENERAL_SYSTEM_PROMPT:
            return "This is a practice reply from the mock model."
        return DONT_KNOW

    def health(self):
        return True


def get_client(config, mock=False):
    if mock:
        return MockLLMClient()
    from providers import load_chain  # here: providers imports LLMError
    return load_chain(config)
