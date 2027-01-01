"""Tests for reviewer/llm.py. The replies are fake, but they use Google's real types."""

import json
import threading
from contextlib import nullcontext
from http.server import BaseHTTPRequestHandler, HTTPServer
from types import SimpleNamespace

import pytest
from google.genai.interactions import Interaction

from reviewer import llm
from reviewer.llm import ModelError, ToolCall, generate, tool_result, user_message

THOUGHT = {"type": "thought", "signature": "c2VjcmV0"}
TEXT = {"type": "model_output", "content": [{"type": "text", "text": "NO BUGS."}]}
CALL = {
    "type": "function_call",
    "id": "call_1",
    "name": "read_file",
    "arguments": {"path": "app/users.py"},
}
TOOL = {"type": "function", "name": "read_file", "parameters": {"type": "object"}}


@pytest.fixture
def model(monkeypatch):
    """A fake Google client. Set model.steps and model.status, then read model.sent."""
    fake = SimpleNamespace(steps=[TEXT], status="completed", usage=None, sent=[])

    def create(**request):
        fake.sent.append(request)
        reply = {"id": "1", "status": fake.status, "steps": fake.steps}
        if fake.usage:
            reply["usage"] = fake.usage
        return Interaction.model_validate(reply)

    client = SimpleNamespace(interactions=SimpleNamespace(create=create))
    monkeypatch.setattr(llm.genai, "Client", lambda api_key: nullcontext(client))
    monkeypatch.setenv("GEMINI_API_KEY", "fake")
    return fake


def test_returns_the_text_of_a_simple_reply(model):
    reply = generate("Review this")

    assert reply.text == "NO BUGS."
    assert reply.tool_calls == ()
    assert model.sent[0]["input"] == "Review this"


def test_google_never_stores_the_conversation(model):
    generate("Review this")

    assert model.sent[0]["store"] is False


def test_sends_tools_only_when_there_are_some(model):
    generate("Review this")
    generate("Review this", tools=[TOOL])

    assert "tools" not in model.sent[0]
    assert model.sent[1]["tools"] == [TOOL]


def test_returns_tool_calls(model):
    model.status = "requires_action"
    model.steps = [THOUGHT, CALL, {**CALL, "id": "call_2"}]

    reply = generate("Review this", tools=[TOOL])

    assert reply.text == ""
    assert reply.tool_calls == (
        ToolCall("call_1", "read_file", {"path": "app/users.py"}),
        ToolCall("call_2", "read_file", {"path": "app/users.py"}),
    )


def test_keeps_the_complete_reply_so_it_can_be_sent_back(model):
    model.status = "requires_action"
    model.steps = [THOUGHT, CALL]
    reply = generate("Review this", tools=[TOOL])

    history = [
        user_message("Review this"),
        *reply.steps,
        tool_result(reply.tool_calls[0], "1: def get_user():"),
    ]
    generate(history, tools=[TOOL])

    assert model.sent[1]["input"] == [
        {"type": "user_input", "content": [{"type": "text", "text": "Review this"}]},
        THOUGHT,
        CALL,
        {
            "type": "function_result",
            "call_id": "call_1",
            "name": "read_file",
            "result": [{"type": "text", "text": "1: def get_user():"}],
            "is_error": False,
        },
    ]


def test_reports_input_tokens(model):
    model.usage = {"total_input_tokens": 1234}

    assert generate("Review this").input_tokens == 1234


@pytest.mark.parametrize("status", ["incomplete", "failed", "requires_continuation"])
def test_refuses_a_reply_that_did_not_finish(model, status):
    model.status = status

    with pytest.raises(ModelError, match=status):
        generate("Review this")


def test_google_library_can_really_send_the_request(monkeypatch):
    """The other tests replace Google's client. This one uses it, with a server on this PC."""
    received = []

    class FakeGoogle(BaseHTTPRequestHandler):
        def do_POST(self):
            received.append(json.loads(self.rfile.read(int(self.headers["Content-Length"]))))
            body = json.dumps({"id": "1", "status": "completed", "steps": [TEXT]}).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *args):
            pass

    with HTTPServer(("127.0.0.1", 0), FakeGoogle) as server:
        threading.Thread(target=server.serve_forever, daemon=True).start()
        monkeypatch.setenv("GEMINI_API_KEY", "fake")
        monkeypatch.setenv("GOOGLE_GEMINI_BASE_URL", f"http://127.0.0.1:{server.server_port}")
        try:
            reply = generate([user_message("Review this"), THOUGHT, CALL], tools=[TOOL])
        finally:
            server.shutdown()

    assert reply.text == "NO BUGS."
    assert received[0]["input"][1:] == [THOUGHT, CALL]
    assert received[0]["store"] is False


@pytest.mark.parametrize("key", ["\x16", "abc\x16", "abc def", "abc\n"])
def test_stops_when_the_key_was_pasted_badly_and_never_shows_it(model, monkeypatch, key):
    monkeypatch.setenv("GEMINI_API_KEY", key)

    with pytest.raises(SystemExit, match="hidden character or a space") as error:
        generate("Review this")
    assert key not in str(error.value)
    assert model.sent == []


def test_stops_when_the_key_is_missing(model, monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY")

    with pytest.raises(SystemExit, match="GEMINI_API_KEY"):
        generate("Review this")
    assert model.sent == []
