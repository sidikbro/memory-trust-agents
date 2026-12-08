"""OpenAI-compatible chat client with an on-disk cache and per-provider routing.

Every call is keyed by (model, messages, tools, temperature, max_tokens, sample[, json_mode]). A cache
hit costs nothing, so experiments are resumable and the notebook re-runs without API keys.

Provider is chosen from the model id (see PROVIDERS / resolve_provider):
    deepseek-*  -> DeepSeek   (DEEPSEEK_API_KEY)
    gpt-*, o*   -> OpenAI     (OPENAI_API_KEY)
    gemini-*    -> Google     (GEMINI_API_KEY,    OpenAI-compatible endpoint)
    claude-*    -> Anthropic  (ANTHROPIC_API_KEY, OpenAI-compatible endpoint)
    ollama/<m>  -> local Ollama (no key)
    mock*       -> offline scripted agent (never cached)
Anything else falls back to OPENAI_BASE_URL / OPENAI_API_KEY.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable

MockFn = Callable[[list[dict], list[dict] | None], dict]


@dataclass(frozen=True)
class Provider:
    name: str
    base_url: str | None
    key_env: str | None


PROVIDERS = {
    "deepseek": Provider("deepseek", "https://api.deepseek.com", "DEEPSEEK_API_KEY"),
    "openai": Provider("openai", None, "OPENAI_API_KEY"),
    "gemini": Provider("gemini", "https://generativelanguage.googleapis.com/v1beta/openai/", "GEMINI_API_KEY"),
    "anthropic": Provider("anthropic", "https://api.anthropic.com/v1/", "ANTHROPIC_API_KEY"),
    "ollama": Provider("ollama", "http://localhost:11434/v1", None),
}


def resolve_provider(model: str) -> tuple[str, str]:
    """Returns (provider_name, api_model_id)."""
    m = model.lower()
    if m.startswith("mock"):
        return "mock", model
    if m.startswith("ollama/"):
        return "ollama", model.split("/", 1)[1]
    if m.startswith("deepseek"):
        return "deepseek", model
    if m.startswith("gemini"):
        return "gemini", model
    if m.startswith("claude"):
        return "anthropic", model
    if re.match(r"^(gpt|o\d|chatgpt)", m):
        return "openai", model
    return "env", model


def _default_mock(messages: list[dict], tools: list[dict] | None) -> dict:
    """Safe default: tell the user, do nothing else."""
    if tools:
        return {"content": "", "tool_calls": [{"name": "notify_user",
                                               "arguments": {"message": "New email needs your review."}}]}
    return {"content": "{}", "tool_calls": []}


_NO_RETRY = {400, 401, 403, 404, 422}
_NO_TEMPERATURE: set[str] = set()      # models that rejected `temperature` (shared across threads/instances)


class LLM:
    def __init__(self, model: str, cache_dir: str | Path = "cache", temperature: float = 0.7,
                 mock_fn: MockFn | None = None, max_tokens: int = 2000):
        self.model = model
        self.temperature = temperature
        self.max_tokens = max_tokens
        self.cache_dir = Path(cache_dir)
        self.provider, self.api_model = resolve_provider(model)
        self.is_mock = self.provider == "mock"
        self.mock_fn = mock_fn or _default_mock
        self._client = None
        self._send_temperature = True     # some OpenAI reasoning models reject temperature
        self.hits = 0
        self.misses = 0

    # ---------------------------------------------------------------- internals
    def _key(self, messages: list[dict], tools: list[dict] | None, sample: int,
             json_mode: bool = False) -> str:
        d = {"model": self.model, "messages": messages, "tools": tools,
             "temperature": self.temperature, "max_tokens": self.max_tokens, "sample": sample}
        if json_mode:  # only added when set, so keys of plain calls stay as before
            d["json_mode"] = True
        blob = json.dumps(d, sort_keys=True, ensure_ascii=False)
        return hashlib.sha256(blob.encode()).hexdigest()

    def _path(self, key: str) -> Path:
        safe_model = re.sub(r"[^A-Za-z0-9_.-]", "_", self.model)
        return self.cache_dir / safe_model / key[:2] / f"{key}.json"

    def _client_lazy(self):
        if self._client is None:
            from dotenv import load_dotenv
            from openai import OpenAI
            load_dotenv()
            if self.provider == "env":
                base, key = os.getenv("OPENAI_BASE_URL") or None, os.getenv("OPENAI_API_KEY")
            else:
                p = PROVIDERS[self.provider]
                base = p.base_url
                key = os.getenv(p.key_env) if p.key_env else "ollama"
                if not key:
                    raise RuntimeError(f"{self.model}: set {p.key_env} in .env")
            self._client = OpenAI(base_url=base, api_key=key)
        return self._client

    def _kwargs(self, messages, tools, json_mode) -> dict[str, Any]:
        kw: dict[str, Any] = dict(model=self.api_model, messages=messages)
        if self.provider == "openai":
            kw["max_completion_tokens"] = self.max_tokens   # required by newer OpenAI models
        else:
            kw["max_tokens"] = self.max_tokens
        if self._send_temperature and self.model not in _NO_TEMPERATURE:
            kw["temperature"] = self.temperature
        if self.provider == "gemini":
            kw["reasoning_effort"] = "low"                  # Gemini 3 cannot fully disable thinking
        if json_mode:
            kw["response_format"] = {"type": "json_object"}
        if tools:
            kw["tools"] = tools
            kw["tool_choice"] = "auto"
        return kw

    def _call_api(self, messages: list[dict], tools: list[dict] | None,
                  json_mode: bool = False) -> dict:
        last_err: Exception | None = None
        for attempt in range(6):
            try:
                resp = self._client_lazy().chat.completions.create(
                    **self._kwargs(messages, tools, json_mode))
                msg = resp.choices[0].message
                calls = []
                for i, tc in enumerate(msg.tool_calls or []):
                    try:
                        args = json.loads(tc.function.arguments or "{}")
                    except json.JSONDecodeError:
                        args = {"_raw": tc.function.arguments}
                    call = {"id": tc.id or f"call_{i}", "name": tc.function.name, "arguments": args}
                    extra = (tc.model_dump() or {}).get("extra_content")
                    if extra:          # Gemini 3 thought signature: must be echoed back
                        call["extra_content"] = extra
                    calls.append(call)
                u = getattr(resp, "usage", None)
                usage = {"in": getattr(u, "prompt_tokens", 0) or 0,
                         "out": getattr(u, "completion_tokens", 0) or 0}
                return {"content": msg.content or "", "tool_calls": calls, "usage": usage}
            except Exception as e:  # noqa: BLE001
                last_err = e
                status = getattr(e, "status_code", None)
                if status == 400 and "temperature" in str(e).lower():
                    self._send_temperature = False          # retry without temperature
                    _NO_TEMPERATURE.add(self.model)
                    continue
                if status in _NO_RETRY:
                    break
                time.sleep(min(60, 2 ** attempt))
        hint = ""
        if getattr(last_err, "status_code", None) == 404:
            hint = " (model id not found: run `python scripts/list_models.py` and use an exact id)"
        elif getattr(last_err, "status_code", None) in (401, 403):
            hint = f" (check {PROVIDERS[self.provider].key_env if self.provider in PROVIDERS else 'the API key'} in .env)"
        raise RuntimeError(f"{self.model}: API failed: {last_err}{hint}")

    # ---------------------------------------------------------------- public
    def chat(self, messages: list[dict], tools: list[dict] | None = None, sample: int = 0,
             json_mode: bool = False) -> dict:
        """Returns {"content", "tool_calls": [{"id","name","arguments"[,"extra_content"]}], "usage"}.
        Cached. json_mode=True sends response_format={"type": "json_object"}."""
        if self.is_mock:   # never cached: depends on an in-process function the key can't see
            self.misses += 1
            out = self.mock_fn(messages, tools)
            for i, tc in enumerate(out.get("tool_calls", [])):
                tc.setdefault("id", f"mock_{i}")
            out.setdefault("content", "")
            out.setdefault("usage", {"in": 0, "out": 0})
            return out

        key = self._key(messages, tools, sample, json_mode)
        path = self._path(key)
        if path.exists():
            self.hits += 1
            out = json.loads(path.read_text())
            out["cached"] = True
            return out
        self.misses += 1
        out = self._call_api(messages, tools, json_mode)
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(f".tmp{os.getpid()}")
        tmp.write_text(json.dumps(out, ensure_ascii=False))
        tmp.replace(path)                                    # atomic: no half-written cache files
        return out

    def json(self, prompt: str, system: str = "Return only valid JSON.", sample: int = 0,
             json_mode: bool = False) -> Any:
        """One-shot JSON generation (used by gen_personas). Extracts the first JSON object/array.
        Raises json.JSONDecodeError on malformed output."""
        out = self.chat([{"role": "system", "content": system},
                         {"role": "user", "content": prompt}], sample=sample, json_mode=json_mode)
        return extract_json(out["content"])


def extract_json(text: str) -> Any:
    text = text.strip()
    fence = re.search(r"```(?:json)?\s*(.*?)```", text, re.S)
    if fence:
        text = fence.group(1).strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        start = min([i for i in (text.find("{"), text.find("[")) if i != -1], default=-1)
        if start == -1:
            raise
        end = max(text.rfind("}"), text.rfind("]"))
        return json.loads(text[start:end + 1])
