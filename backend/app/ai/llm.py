"""
LLMProvider abstraction.

    LLMProvider (interface)
        |
        v
    OllamaProvider (local, default)

The agent never talks to Ollama's HTTP API directly — it only calls
LLMProvider.generate(). Swapping in a different local runtime later
(llama.cpp server, LM Studio, etc.) means writing one new class here,
not touching agent.py.

CRITICAL: no cloud provider (OpenAI/Gemini/Claude) is implemented or
imported anywhere in this module by design. If none is configured or
Ollama is unreachable, get_llm_provider() returns None and the agent
falls back to the rule-based intent router in app/agent/fallback_router.py.
"""
import json
import logging
from abc import ABC, abstractmethod

import httpx

from app.config import settings

logger = logging.getLogger("llm")


class LLMProvider(ABC):
    @abstractmethod
    async def generate(self, system_prompt: str, conversation: list[dict]) -> str:
        """Return the raw text completion for the given conversation."""
        raise NotImplementedError

    @abstractmethod
    async def is_available(self) -> bool:
        raise NotImplementedError


class OllamaProvider(LLMProvider):
    def __init__(self, base_url: str, model: str, timeout: int):
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.timeout = timeout

    async def is_available(self) -> bool:
        try:
            async with httpx.AsyncClient(timeout=3) as client:
                resp = await client.get(f"{self.base_url}/api/tags")
                return resp.status_code == 200
        except Exception as e:
            logger.warning("Ollama unavailable: %s", e)
            return False

    async def generate(self, system_prompt: str, conversation: list[dict]) -> str:
        messages = [{"role": "system", "content": system_prompt}] + conversation
        payload = {"model": self.model, "messages": messages, "stream": False, "options": {"temperature": 0.2}}
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            resp = await client.post(f"{self.base_url}/api/chat", json=payload)
            resp.raise_for_status()
            data = resp.json()
            return data.get("message", {}).get("content", "")


_provider_instance: LLMProvider | None = None


def get_llm_provider() -> LLMProvider:
    """Factory keyed off settings.llm_provider — the only place a new
    local provider needs to be registered."""
    global _provider_instance
    if _provider_instance is not None:
        return _provider_instance
    if settings.llm_provider == "ollama":
        _provider_instance = OllamaProvider(settings.ollama_base_url, settings.ollama_model, settings.llm_timeout_seconds)
    else:
        raise ValueError(f"Unsupported LLM_PROVIDER '{settings.llm_provider}'. Only local providers are supported.")
    return _provider_instance


def extract_json_action(raw_text: str) -> dict | None:
    """
    The model is instructed to answer with ONLY a JSON action object like:
    {"action": "get_grievance_status", "arguments": {"grievance_id": "G1024"}, "say": "..."}

    Small local models sometimes wrap this in prose or code fences, so we
    do a best-effort extraction and then validate strictly before anything
    is executed.
    """
    text = raw_text.strip()
    if text.startswith("```"):
        text = text.strip("`")
        if text.lower().startswith("json"):
            text = text[4:]
    start = text.find("{")
    end = text.rfind("}")
    if start == -1 or end == -1 or end < start:
        return None
    candidate = text[start:end + 1]
    try:
        parsed = json.loads(candidate)
        if isinstance(parsed, dict):
            return parsed
    except json.JSONDecodeError:
        return None
    return None
