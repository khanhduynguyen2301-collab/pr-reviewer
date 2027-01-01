"""The only file that talks to the model."""

import os
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any

from google import genai

MODEL = os.environ.get("MODEL", "gemini-3.5-flash-lite")
FINISHED = ("completed", "requires_action")  # requires_action: it waits for a tool result


class ModelError(Exception):
    """The model did not finish its reply."""


@dataclass(frozen=True)
class ToolCall:
    """The model asks us to run a tool. We decide whether and how."""

    id: str
    name: str
    arguments: dict[str, Any]


@dataclass(frozen=True)
class Reply:
    text: str
    tool_calls: tuple[ToolCall, ...]
    steps: tuple[dict[str, Any], ...]  # the complete reply, to send back in the history
    input_tokens: int


def generate(
    prompt: str | Sequence[dict[str, Any]],
    tools: Sequence[dict[str, Any]] = (),
    thinking: str = "medium",
) -> Reply:
    """Send one prompt, or a full history, to the model and return its reply."""
    key = os.environ.get("GEMINI_API_KEY")
    if not key:
        raise SystemExit("GEMINI_API_KEY is not set. See README.md.")
    if not key.isprintable() or " " in key:
        raise SystemExit("GEMINI_API_KEY has a hidden character or a space. Paste it again.")

    request: dict[str, Any] = {
        "model": MODEL,
        "input": prompt if isinstance(prompt, str) else list(prompt),
        "generation_config": {"thinking_level": thinking},
        "store": False,  # Google keeps no copy for later calls, so we send the full history
    }
    if tools:
        request["tools"] = list(tools)

    with genai.Client(api_key=key) as client:  # keeps the connection open during the call
        result = client.interactions.create(**request)
    if result.status not in FINISHED:
        raise ModelError(f"The model did not finish its reply (status: {result.status}).")

    steps = result.steps or []
    return Reply(
        text=result.output_text or "",
        tool_calls=tuple(
            ToolCall(step.id, step.name, step.arguments)
            for step in steps
            if step.type == "function_call"
        ),
        steps=tuple(step.model_dump(mode="json", exclude_none=True) for step in steps),
        input_tokens=(result.usage.total_input_tokens or 0) if result.usage else 0,
    )


def user_message(text: str) -> dict[str, Any]:
    """A message from us, for the history."""
    return {"type": "user_input", "content": [{"type": "text", "text": text}]}


def tool_result(call: ToolCall, text: str, is_error: bool = False) -> dict[str, Any]:
    """The answer to one tool call, for the history."""
    return {
        "type": "function_result",
        "call_id": call.id,
        "name": call.name,
        "result": [{"type": "text", "text": text}],
        "is_error": is_error,
    }
