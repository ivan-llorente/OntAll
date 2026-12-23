"""A stand-in for the model that says what the test tells it to. It tests everything around the model, never the model."""
import json

from strands.models import Model


class Scripted(Model):
    def __init__(self, *turns):
        self.turns, self.seen = list(turns), []

    def update_config(self, **_):
        pass

    def get_config(self):
        return {"model_id": "scripted"}

    def structured_output(self, *_, **__):
        raise NotImplementedError

    async def stream(self, messages, tool_specs=None, system_prompt=None, **_):
        self.seen.append(json.loads(json.dumps({"messages": messages, "tools": tool_specs, "system": system_prompt}, default=str)))
        turn = self.turns.pop(0) if self.turns else "ok"
        if isinstance(turn, Exception):
            raise turn
        calls = [t for t in turn if not isinstance(t, str)] if isinstance(turn, list) else []
        text = turn if isinstance(turn, str) else next((t for t in turn if isinstance(t, str)), None)
        yield {"messageStart": {"role": "assistant"}}
        if text:
            yield {"contentBlockStart": {"start": {}}}
            yield {"contentBlockDelta": {"delta": {"text": text}}}
            yield {"contentBlockStop": {}}
        for n, (name, given) in enumerate(calls):
            yield {"contentBlockStart": {"start": {"toolUse": {"name": name, "toolUseId": f"t{len(self.seen)}-{n}"}}}}
            yield {"contentBlockDelta": {"delta": {"toolUse": {"input": json.dumps(given)}}}}
            yield {"contentBlockStop": {}}
        yield {"messageStop": {"stopReason": "tool_use" if calls else "end_turn"}}
        yield {"metadata": {"usage": {"inputTokens": 1, "outputTokens": 1, "totalTokens": 2}, "metrics": {"latencyMs": 1}}}
