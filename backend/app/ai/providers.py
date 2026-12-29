"""Gemini and Groq behind one interface. Keys stay on the server, and models are set by environment variables."""
import json
from dataclasses import dataclass, field
from typing import Any

import httpx

from ..config import config


class AIError(Exception):
    pass


@dataclass
class ToolCall:
    id: str
    name: str
    args: dict[str, Any]


@dataclass
class Reply:
    text: str = ""
    calls: list[ToolCall] = field(default_factory=list)
    raw: Any = None


@dataclass
class Turn:
    """role is user, assistant or tool."""
    role: str
    text: str = ""
    raw: Any = None
    results: list[tuple[ToolCall, dict[str, Any]]] = field(default_factory=list)


def provider_name() -> str | None:
    want = config.ai_provider.lower()
    if want in ("", "gemini") and config.gemini_api_key:
        return "gemini"
    if want in ("", "groq") and config.groq_api_key:
        return "groq"
    return None


def complete(system: str, turns: list[Turn], tools: list[dict[str, Any]] | None = None, json_mode: bool = False) -> Reply:
    name = provider_name()
    if not name:
        raise AIError("No AI provider is configured.")
    try:
        return (_gemini if name == "gemini" else _groq)(system, turns, tools or [], json_mode)
    except httpx.HTTPStatusError as e:
        raise AIError(f"{name} returned {e.response.status_code}") from e  # never the URL or headers
    except (httpx.HTTPError, KeyError, IndexError, ValueError) as e:
        raise AIError(f"{name} failed: {type(e).__name__}") from e


def _gemini(system: str, turns: list[Turn], tools: list[dict], json_mode: bool) -> Reply:
    contents = []
    for t in turns:
        if t.role == "tool":
            contents.append({"role": "user", "parts": [{"functionResponse": {"name": c.name, "response": r, **({"id": c.id} if c.id else {})}} for c, r in t.results]})
        elif t.raw is not None:
            contents.append(t.raw)  # returned untouched so thought signatures survive
        else:
            contents.append({"role": "model" if t.role == "assistant" else "user", "parts": [{"text": t.text}]})
    body: dict[str, Any] = {"systemInstruction": {"parts": [{"text": system}]}, "contents": contents,
                            "generationConfig": {"temperature": 0.2, "maxOutputTokens": 2048}}
    if json_mode:
        body["generationConfig"]["responseMimeType"] = "application/json"
    if tools:
        body["tools"] = [{"functionDeclarations": tools}]
    r = httpx.post(f"https://generativelanguage.googleapis.com/v1beta/models/{config.gemini_model}:generateContent", json=body, timeout=45,
                   headers={"x-goog-api-key": config.gemini_api_key or ""})
    r.raise_for_status()
    content = r.json()["candidates"][0].get("content") or {"role": "model", "parts": []}
    parts = content.get("parts", [])
    return Reply("".join(p["text"] for p in parts if p.get("text") and not p.get("thought")),
                 [ToolCall(p["functionCall"].get("id", ""), p["functionCall"]["name"], p["functionCall"].get("args") or {}) for p in parts if "functionCall" in p],
                 content)


def _groq(system: str, turns: list[Turn], tools: list[dict], json_mode: bool) -> Reply:
    messages: list[dict[str, Any]] = [{"role": "system", "content": system}]
    for t in turns:
        if t.role == "tool":
            messages += [{"role": "tool", "tool_call_id": c.id, "content": json.dumps(r, default=str)} for c, r in t.results]
        else:
            messages.append(t.raw if t.raw is not None else {"role": t.role, "content": t.text})
    body: dict[str, Any] = {"model": config.groq_model, "messages": messages, "temperature": 0.2, "max_completion_tokens": 2048}
    if json_mode:
        body["response_format"] = {"type": "json_object"}
    if tools:
        body["tools"] = [{"type": "function", "function": t} for t in tools]
    r = httpx.post("https://api.groq.com/openai/v1/chat/completions", json=body, timeout=45, headers={"Authorization": f"Bearer {config.groq_api_key}"})
    r.raise_for_status()
    m = r.json()["choices"][0]["message"]
    calls = [ToolCall(c["id"], c["function"]["name"], json.loads(c["function"]["arguments"] or "{}")) for c in m.get("tool_calls") or []]
    raw = {"role": "assistant", "content": m.get("content") or "", **({"tool_calls": m["tool_calls"]} if calls else {})}
    return Reply(m.get("content") or "", calls, raw)
