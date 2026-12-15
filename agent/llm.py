"""Talking to the language model.

LLMClient sends the conversation plus the list of tools to any
OpenAI-compatible chat API and returns the model's reply. The reply either
contains text or one or more tool calls ("please run search_docs with these
arguments"). The model never runs anything itself; our code does.

ScriptedLLM returns pre-written replies. Tests use it to check the agent loop
without calling a real model.
"""

import json
import time

import openai
from openai import OpenAI

from .config import settings


class LLMClient:
    def __init__(self, model: str = settings.chat_model):
        self.client = OpenAI(api_key=settings.llm_api_key, base_url=settings.llm_base_url or None)
        self.model = model
        self.tokens_used = 0

    def chat(self, messages: list[dict], tools: list[dict]) -> dict:
        """One model call. Retries with a growing wait when the free tier is
        busy (HTTP 429 rate limit or 503 overloaded)."""
        wait = 5
        for attempt in range(6):
            try:
                response = self.client.chat.completions.create(
                    model=self.model, messages=messages, tools=tools, temperature=0)
                break
            except (openai.RateLimitError, openai.InternalServerError, openai.APIConnectionError):
                if attempt == 5:
                    raise
                time.sleep(wait)
                wait = min(wait * 2, 60)
        if response.usage:
            self.tokens_used += response.usage.total_tokens
        # model_dump keeps provider-specific fields (Gemini sends a "thought
        # signature" with tool calls that must be sent back unchanged).
        return response.choices[0].message.model_dump(exclude_none=True)


class ScriptedLLM:
    """Replays a fixed list of replies, one per call. For tests only."""

    def __init__(self, replies: list[dict]):
        self.replies = list(replies)
        self.tokens_used = 0
        self.calls = 0

    def chat(self, messages: list[dict], tools: list[dict]) -> dict:
        self.calls += 1
        return self.replies.pop(0)


def tool_call(name: str, call_id: str = "call_1", **arguments) -> dict:
    """Build an assistant message that calls one tool (handy for ScriptedLLM)."""
    return {"role": "assistant", "content": None,
            "tool_calls": [{"id": call_id, "type": "function",
                            "function": {"name": name, "arguments": json.dumps(arguments)}}]}
