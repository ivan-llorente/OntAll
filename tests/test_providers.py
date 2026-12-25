"""Each provider with the real class of Strands, against a server of our own that speaks as theirs. No real model is called."""
import json
import re
import threading
import warnings
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest
from pydantic import BaseModel
from strands import Agent, tool

import evaluate
import explain
from assistant import providers

VARIABLES = ("MODEL_PROVIDER", "MODEL_ID", "MODEL_URL", "MODEL_KEY", "OLLAMA_CONTEXT_LENGTH", "AWS_BEARER_TOKEN_BEDROCK", "AWS_PROFILE", *(p.key for p in providers.PROVIDERS.values() if p.key))


@pytest.fixture
def set_(monkeypatch):
    """Only what each test sets, and no AWS credentials but those of the test."""
    for name in VARIABLES:
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setattr(providers, "_aws", lambda: False)

    def put(**given):
        for name, value in given.items():
            monkeypatch.setenv(name, value)
    return put


def now():
    p = providers.provider()
    return p["provider"], p["model"], p["ready"]


# ---- Which one is used

def test_the_first_with_a_key_and_nobody_by_surprise(set_, monkeypatch):
    monkeypatch.setattr(providers, "_aws", lambda: True)
    assert now() == ("anthropic", "claude-sonnet-5-6", False)       # AWS credentials for something else do not choose Bedrock
    set_(MISTRAL_API_KEY="x")
    assert now() == ("mistral", "mistral-large-4", True)
    set_(GEMINI_API_KEY="x")
    assert now() == ("gemini", "gemini-3.8-flash", True)
    set_(MODEL_PROVIDER="bedrock")
    assert now() == ("bedrock", "bedrock/global.anthropic.claude-sonnet-5-6", True)
    set_(MODEL_PROVIDER="nobody")
    with pytest.raises(ValueError, match="one of: anthropic, openai, gemini, mistral, bedrock, ollama, compatible"):
        now()


@pytest.mark.parametrize("given, expected", [
    ({"MODEL_ID": "ollama/qwen3:8b"}, ("ollama", "ollama/qwen3:8b", True)),
    ({"MODEL_ID": "gemini-4-neon", "ANTHROPIC_API_KEY": "x"}, ("gemini", "gemini-4-neon", False)),
    ({"MODEL_ID": "gpt-oss:20b", "MODEL_PROVIDER": "ollama"}, ("ollama", "ollama/gpt-oss:20b", True)),       # it begins as one of OpenAI, and is not
    ({"MODEL_ID": "openai/gpt-oss-120b", "MODEL_PROVIDER": "compatible", "MODEL_URL": "http://x"}, ("compatible", "compatible/openai/gpt-oss-120b", True)),
    ({"MODEL_ID": "my-own", "ANTHROPIC_API_KEY": "x"}, ("anthropic", "anthropic/my-own", True))])
def test_the_name_says_whose_it_is(set_, given, expected):
    set_(**given)
    assert now() == expected
    again = providers.provider(expected[1])     # an experiment keeps only the name
    assert (again["provider"], again["model"]) == expected[:2]


@pytest.mark.parametrize("given, key", [({"MODEL_PROVIDER": "ollama"}, "MODEL_ID"), ({"MODEL_PROVIDER": "compatible", "MODEL_ID": "x"}, "MODEL_URL"),
                                        ({"MODEL_PROVIDER": "compatible", "MODEL_URL": "http://x"}, "MODEL_ID"), ({"MODEL_PROVIDER": "bedrock"}, "AWS_BEARER_TOKEN_BEDROCK"), ({"MODEL_PROVIDER": "gemini"}, "GEMINI_API_KEY")])
def test_it_says_what_is_missing(set_, given, key):
    set_(**given)
    p = providers.provider()
    assert key in p["key"] and not p["ready"]
    with pytest.raises(RuntimeError, match="is not set"):
        providers.make_model()


def test_where_people_choose_it():
    home = (explain.HERE / "web/app/(staff)/overview/page.tsx").read_text(encoding="utf-8")
    assert re.findall(r'^  \["(\w+)", "[^"]+", \["export', home, re.M) == list(providers.PROVIDERS)
    readme = (explain.HERE / "README.md").read_text(encoding="utf-8")
    assert all(f"`{id}`" in readme and (not p.key or p.key in readme and p.key in home) for id, p in providers.PROVIDERS.items())


# ---- Calling each one: it opens a tool, answers, and gives a structured result

class Verdict(BaseModel):
    right: bool


def turn_of(tools, results):
    """What the invented model does: the structured result if it can, otherwise the tool once, and then it answers."""
    if "Verdict" in tools:
        return "Verdict", {"right": True}
    return None if results else ("open_topic", {"topic": "cards"})


def chat(body):     # OpenAI's Chat Completions and Mistral's, which is almost the same
    call = turn_of([t["function"]["name"] for t in body.get("tools", [])], [m for m in body["messages"] if m["role"] == "tool"])
    delta = {"role": "assistant", "content": "", "tool_calls": [{"index": 0, "id": "abcdefghi", "type": "function", "function": {"name": call[0], "arguments": json.dumps(call[1])}}]} if call else {"role": "assistant", "content": "Done"}
    base = {"id": "1", "object": "chat.completion.chunk", "created": 1, "model": body["model"]}
    usage = {"prompt_tokens": 100, "completion_tokens": 5, "total_tokens": 105, "prompt_tokens_details": {"cached_tokens": 80}}
    chunks = [{**base, "choices": [{"index": 0, "delta": delta, "finish_reason": None}]}, {**base, "choices": [{"index": 0, "delta": {"content": ""}, "finish_reason": "tool_calls" if call else "stop"}], "usage": usage}]
    return "text/event-stream", "".join(f"data: {json.dumps(c)}\n\n" for c in chunks) + "data: [DONE]\n\n"


def ollama(body):
    call = turn_of([t["function"]["name"] for t in body.get("tools", [])], [m for m in body["messages"] if m["role"] == "tool"])
    said = {"role": "assistant", "content": "", "tool_calls": [{"function": {"name": call[0], "arguments": call[1]}}]} if call else {"role": "assistant", "content": "Done"}
    return "application/x-ndjson", "".join(json.dumps(x) + "\n" for x in ({"model": body["model"], "message": said, "done": False},
                                           {"model": body["model"], "message": {"role": "assistant", "content": ""}, "done": True, "done_reason": "stop", "prompt_eval_count": 100, "eval_count": 5}))


def gemini(body):
    parts = [p for c in body["contents"] for p in c["parts"]]
    call = turn_of([f["name"] for t in body.get("tools", []) for f in t["functionDeclarations"]], [p for p in parts if "functionResponse" in p])
    said = {"functionCall": {"name": call[0], "args": call[1]}, "thoughtSignature": "c2lnbmF0dXJl"} if call else {"text": "Done"}
    if not call:        # Gemini refuses the next request if its signature does not come back
        assert [p["thoughtSignature"] for p in parts if "functionCall" in p] == ["c2lnbmF0dXJl"]
    return "text/event-stream", "data: " + json.dumps({"candidates": [{"content": {"role": "model", "parts": [said]}, "finishReason": "STOP"}], "usageMetadata": {"promptTokenCount": 100, "candidatesTokenCount": 5, "totalTokenCount": 105, "cachedContentTokenCount": 80}}) + "\r\n\r\n"


def bedrock(body):
    blocks = [b for m in body["messages"] for b in m["content"]]
    call = turn_of([t["toolSpec"]["name"] for t in body.get("toolConfig", {}).get("tools", []) if "toolSpec" in t], [b for b in blocks if "toolResult" in b])
    said = {"toolUse": {"toolUseId": "t1", "name": call[0], "input": call[1]}} if call else {"text": "Done"}
    return "application/json", json.dumps({"output": {"message": {"role": "assistant", "content": [said]}}, "stopReason": "tool_use" if call else "end_turn",
                                           "usage": {"inputTokens": 20, "outputTokens": 5, "totalTokens": 105, "cacheReadInputTokens": 80}, "metrics": {"latencyMs": 1}})


@pytest.fixture
def vendor():
    """A server that answers as all of them, and keeps what it was asked."""
    asked = []

    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def do_POST(self):
            body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            asked.append((self.path, dict(self.headers), body))
            speaks = next(f for part, f in (("/chat/completions", chat), ("/api/chat", ollama), ("GenerateContent", gemini), ("/converse", bedrock)) if part in self.path)
            kind, text = speaks(body)
            self.send_response(200)
            self.send_header("Content-Type", kind)
            self.send_header("Content-Length", str(len(text.encode())))
            self.end_headers()
            self.wfile.write(text.encode())

        def log_message(self, *_):
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{server.server_address[1]}", asked
    server.shutdown()
    server.server_close()


@pytest.mark.parametrize("id, model, given", [
    ("gemini", "gemini-3.8-flash", {"GEMINI_API_KEY": "a-key"}), ("mistral", "mistral-large-4", {"MISTRAL_API_KEY": "a-key"}),
    ("bedrock", "bedrock/global.anthropic.claude-sonnet-5-6", {"AWS_ACCESS_KEY_ID": "a-key", "AWS_SECRET_ACCESS_KEY": "x", "AWS_REGION": "eu-west-1"}),
    ("ollama", "ollama/qwen3", {}), ("compatible", "compatible/a/model", {"MODEL_KEY": "a-key"})])
def test_it_calls_tools_answers_and_gives_structured_results(set_, vendor, monkeypatch, id, model, given):
    url, asked = vendor
    set_(**given, MODEL_URL=f"{url}/v1", OLLAMA_HOST=url, GOOGLE_GEMINI_BASE_URL=url, AWS_ENDPOINT_URL_BEDROCK_RUNTIME=url, NO_PROXY="*", no_proxy="*")
    if id == "bedrock":
        monkeypatch.setattr(providers, "_aws", lambda: True)
    p, opened = providers.provider(model), []
    assert p["ready"] and p["provider"] == id
    real = providers.make_model

    def make(name):
        made = real(name)
        if id == "mistral":     # its address is not in a variable
            made.client_args["server_url"] = url
        if id == "bedrock":     # whole replies, because in parts they are in a binary format
            made.update_config(streaming=False)
        return made
    monkeypatch.setattr(evaluate, "make_model", make)
    counted = evaluate.Counted(p)

    @tool
    def open_topic(topic: str) -> str:
        """Opens a topic."""
        opened.append(topic)
        return "Cards cost nothing"

    with warnings.catch_warnings():
        warnings.simplefilter("error", UserWarning)
        agent = Agent(model=counted(), tools=[open_topic], system_prompt="Rules", callback_handler=None)
        assert str(agent("Hello")).strip() == "Done" and opened == ["cards"]
        assert Agent(model=counted(), callback_handler=None)("Is it right?", structured_output_model=Verdict).structured_output.right
    first = asked[0]
    assert "model" not in first[2] or first[2]["model"] == providers.belongs(model)[1]
    assert not given or any("a-key" in v for v in first[1].values())
    used, whole = counted.total(), id in ("ollama", "mistral")      # these two do not say what came from the cache
    assert used["calls"] == 3 == len(asked) and used["inputTokens"] == 3 * (100 if whole else 20) and used.get("cacheReadInputTokens", 0) == (0 if whole else 240) and used["outputTokens"] == 15
    if id == "ollama":
        assert first[2]["options"]["num_ctx"] == providers.CONTEXT
    if id == "bedrock":
        assert "cachePoint" in json.dumps(first[2]) and first[2]["inferenceConfig"]["maxTokens"] == 8000
