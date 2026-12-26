"""The chain of model servers: free cloud tiers first, on-board model last.

Every provider speaks the OpenAI ``/chat/completions`` shape, so Gemini, Groq,
a lab GPU running Ollama and llama.cpp on the AXON differ only in the entry in
``providers.json``. Free limits change often and are not hard-coded: a
provider that answers 429 or fails is simply rested for a while and the next
one is tried. Stdlib only, like llm_client.py.

Failover happens only before the first token. Once a visitor has heard the
start of an answer, a second model must not finish it.
"""

import json
import logging
import os
import time
import urllib.error
import urllib.request

from llm_client import LLMError

log = logging.getLogger("ragd.providers")


class ProviderClient:
    def __init__(self, name, base_url, model, api_key="", max_tokens=160,
                 temperature=0.2, timeout_s=4.0, extra=None):
        self.name = name
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.api_key = api_key
        self.max_tokens = int(max_tokens)
        self.temperature = float(temperature)
        self.timeout_s = float(timeout_s)   # longest silence tolerated
        self.extra = extra or {}

    def stream(self, messages):
        """Yield text fragments. Raises LLMError (with .retry_after)."""
        payload = dict(self.extra, model=self.model, messages=messages,
                       max_tokens=self.max_tokens,
                       temperature=self.temperature, stream=True)
        headers = {"Content-Type": "application/json",
                   "User-Agent": "punch-ragd/2"}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"
        req = urllib.request.Request(
            f"{self.base_url}/chat/completions",
            data=json.dumps(payload).encode("utf-8"), headers=headers,
            method="POST")
        try:
            with urllib.request.urlopen(req, timeout=self.timeout_s) as resp:
                finished = False
                for raw in resp:
                    line = raw.decode("utf-8", "replace").strip()
                    if not line.startswith("data:"):
                        continue
                    data = line[5:].strip()
                    if data == "[DONE]":
                        finished = True
                        break
                    choice = (json.loads(data).get("choices") or [{}])[0]
                    text = (choice.get("delta") or {}).get("content")
                    if text:
                        yield text
                    if choice.get("finish_reason"):
                        finished = True
                if not finished:
                    raise LLMError(f"{self.name}: stream ended early")
        except urllib.error.HTTPError as exc:
            err = LLMError(f"{self.name}: HTTP {exc.code}")
            err.status = exc.code
            err.retry_after = exc.headers.get("Retry-After") if exc.headers else None
            raise err
        except LLMError:
            raise
        except Exception as exc:  # noqa: BLE001 - DNS, TLS, timeout, bad JSON
            raise LLMError(f"{self.name}: {type(exc).__name__}: {exc}")


class ProviderChain:
    def __init__(self, providers, clock=time.monotonic):
        self.providers = list(providers)
        self._clock = clock
        self._resting = {}          # name -> time it may be tried again
        self.last_used = None

    @property
    def model(self):
        return "+".join(p.name for p in self.providers)

    def _rest(self, provider, error):
        status = getattr(error, "status", None)
        if status == 429:
            try:
                seconds = float(getattr(error, "retry_after", None))
            except (TypeError, ValueError):
                seconds = 60.0
        elif status in (400, 401, 403, 404):
            seconds = 3600.0        # a wrong key or model will not fix itself
        else:
            seconds = 20.0
        self._resting[provider.name] = self._clock() + seconds
        log.warning("%s; resting %.0fs", error, seconds)

    def stream(self, messages):
        last = LLMError("no model provider is available")
        for provider in self.providers:
            if self._clock() < self._resting.get(provider.name, 0):
                continue
            started = False
            try:
                for text in provider.stream(messages):
                    started = True
                    self.last_used = provider.name
                    yield text
                if started:
                    return
                last = LLMError(f"{provider.name}: empty reply")
                self._rest(provider, last)
            except LLMError as exc:
                self._rest(provider, exc)
                if started:
                    raise
                last = exc
        raise last

    def complete(self, messages):
        return "".join(self.stream(messages)).strip()

    def health(self):
        return bool(self.providers)


def load_chain(config):
    """Providers from config.providers_file, else the single local server."""
    path = config.providers_file
    if path and os.path.exists(path):
        with open(path, encoding="utf-8") as fh:
            entries = json.load(fh)
    else:
        entries = [{"name": "onboard", "base_url": config.llm_base_url + "/v1",
                    "model": config.llm_model}]
    providers = []
    for entry in entries:
        key_env = entry.get("api_key_env")
        key = os.environ.get(key_env, "") if key_env else ""
        if key_env and not key:
            log.info("provider %s skipped: %s is not set", entry["name"], key_env)
            continue
        providers.append(ProviderClient(
            entry["name"], entry["base_url"], entry["model"], api_key=key,
            max_tokens=entry.get("max_tokens", config.llm_max_tokens),
            temperature=config.llm_temperature,
            timeout_s=entry.get("timeout_s", config.llm_timeout_s),
            extra=entry.get("extra")))
    return ProviderChain(providers)
