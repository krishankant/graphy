"""Talking to a language model: Ollama locally, or a scripted fake for tests.

Every call is cached on disk (var/llm-cache.json) keyed by model + prompt, so
re-running a lesson costs nothing and gives the same output.
"""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
from typing import Callable, Protocol

import httpx

CACHE = Path(os.environ.get("GRAPHY_VAR", "var")) / "llm-cache.json"


class LLM(Protocol):
    name: str

    def complete(self, prompt: str, system: str = "", json_mode: bool = False) -> str: ...


class OllamaLLM:
    def __init__(self, model: str | None = None, host: str | None = None, cache: bool = True):
        self.model = model or os.environ.get("GRAPHY_MODEL", "qwen3.5:4b")
        self.host = host or os.environ.get("OLLAMA_HOST", "http://localhost:11434")
        self.name = f"ollama:{self.model}"
        self.cache = cache
        self._mem = json.loads(CACHE.read_text()) if cache and CACHE.exists() else {}

    def complete(self, prompt: str, system: str = "", json_mode: bool = False) -> str:
        key = hashlib.sha256(json.dumps([self.model, system, prompt, json_mode]).encode()).hexdigest()
        if self.cache and key in self._mem:
            return self._mem[key]
        body = {
            "model": self.model,
            "messages": ([{"role": "system", "content": system}] if system else [])
            + [{"role": "user", "content": prompt}],
            "stream": False,
            "think": False,
            "options": {"temperature": 0, "num_ctx": 8192, "num_predict": 2048},  # cap: small models can loop in JSON mode
        }
        if json_mode:
            body["format"] = "json"
        r = httpx.post(f"{self.host}/api/chat", json=body, timeout=300)
        r.raise_for_status()
        text = r.json()["message"]["content"]
        if self.cache:
            self._mem[key] = text
            CACHE.parent.mkdir(parents=True, exist_ok=True)
            CACHE.write_text(json.dumps(self._mem))
        return text


class ScriptedLLM:
    """A fake model for tests: answers with a function of the prompt."""

    def __init__(self, fn: Callable[[str], str]):
        self.fn = fn
        self.name = "scripted"
        self.prompts: list[str] = []

    def complete(self, prompt: str, system: str = "", json_mode: bool = False) -> str:
        self.prompts.append(prompt)
        return self.fn(prompt)
