"""Who the model comes from. To add a provider: a line in PROVIDERS and, if Strands has a class of its own for it, a branch in make_model."""
import functools
import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Provider:
    name: str               # as people read it
    key: str | None         # the variable with its key. Without one, ready_for says what is missing
    model: str | None       # the usual one, if there is one that everybody can use
    starts: tuple = ()      # how the names of its models begin. Any other needs the provider in front, as in ollama/qwen3


# With several keys and no MODEL_PROVIDER, the first one goes. Those without a key of their own are only used when somebody chooses them
PROVIDERS = {
    "anthropic": Provider("Anthropic", "ANTHROPIC_API_KEY", "claude-sonnet-5-6", ("claude-",)),
    "openai": Provider("OpenAI", "OPENAI_API_KEY", "gpt-6.2-sol", ("gpt-",)),
    "gemini": Provider("Google Gemini", "GEMINI_API_KEY", "gemini-3.8-flash", ("gemini-",)),
    "mistral": Provider("Mistral", "MISTRAL_API_KEY", "mistral-large-4", ("mistral-", "ministral-", "magistral-")),
    "bedrock": Provider("Amazon Bedrock", None, "global.anthropic.claude-sonnet-5-6"),
    "ollama": Provider("Ollama", None, None),               # on this computer, or where OLLAMA_HOST says
    "compatible": Provider("OpenAI-compatible", None, None)}    # any other service that speaks as OpenAI's Chat Completions, at MODEL_URL

CONTEXT = 32768     # tokens that Ollama keeps for each conversation. Its own default, 4096, silently cuts the rules and the map


def belongs(model):
    """(provider, name of the model for it), or None if the name does not say whose it is."""
    first, _, rest = model.partition("/")
    if rest and first in PROVIDERS:
        return first, rest
    return next(((id, model) for id, p in PROVIDERS.items() if p.starts and model.startswith(p.starts)), None)


@functools.lru_cache(maxsize=1)
def _aws():
    """Whether AWS finds credentials, wherever they are: variables, a profile, SSO or the role of the machine. Once, because it can take a second."""
    import boto3
    from botocore.exceptions import BotoCoreError
    try:
        return boto3.Session().get_credentials() is not None
    except BotoCoreError:       # a profile that does not exist
        return False


def _missing(id, model):
    """What has to be set before this provider can be called, or None."""
    if id == "bedrock":
        return None if os.environ.get("AWS_BEARER_TOKEN_BEDROCK") or _aws() else "An AWS credential (AWS_PROFILE or AWS_BEARER_TOKEN_BEDROCK)"
    if id == "compatible" and not os.environ.get("MODEL_URL"):
        return "MODEL_URL"
    if not model:
        return "MODEL_ID"
    key = PROVIDERS[id].key
    return key if key and not os.environ.get(key) else None


def provider(model=None):
    """Which model to use. Without one, MODEL_ID and MODEL_PROVIDER if they are set, otherwise the usual one of the first provider with a key.
    `model` is a name that can be given here again and says whose it is: with the provider in front if it does not begin as the provider's own."""
    if model:
        if not (found := belongs(model)):
            starts = ", ".join(s for p in PROVIDERS.values() for s in p.starts)
            raise ValueError(f"The name of a model must begin with {starts} or its provider ({', '.join(PROVIDERS)}), as in ollama/{model}, not {model}")
        id, name = found
    else:
        id, name = os.environ.get("MODEL_PROVIDER"), os.environ.get("MODEL_ID")
        if id and id not in PROVIDERS:
            raise ValueError(f"MODEL_PROVIDER must be one of: {', '.join(PROVIDERS)}")
        found = belongs(name) if name else None
        id = id or (found and found[0]) or next((x for x, p in PROVIDERS.items() if p.key and os.environ.get(p.key)), "anthropic")
        name = found[1] if found and found[0] == id else name or PROVIDERS[id].model
    missing = _missing(id, name)
    full = id if not name else name if belongs(name) == (id, name) else f"{id}/{name}"
    return {"provider": id, "model": full, "key": missing or PROVIDERS[id].key, "ready": not missing}


def make_model(model=None):
    p = provider(model)
    if not p["ready"]:
        raise RuntimeError(f"{p['key']} is not set")
    id, (_, name) = p["provider"], belongs(p["model"])
    args = {"api_key": os.environ[PROVIDERS[id].key]} if PROVIDERS[id].key else {}
    if id == "anthropic":
        from strands.models import CacheConfig
        from strands.models.anthropic import AnthropicModel
        args["default_headers"] = {"Connection": "close"}   # Strands uses a new event loop per call, and a connection cannot outlive its own
        return AnthropicModel(client_args=args, model_id=name, max_tokens=8000, cache_config=CacheConfig(strategy="auto"))
    if id == "openai":
        from strands.models.openai_responses import OpenAIResponsesModel   # current OpenAI models only take tools through Responses
        return OpenAIResponsesModel(client_args=args, model_id=name)
    if id == "gemini":
        from strands.models.gemini import GeminiModel
        return GeminiModel(client_args=args, model_id=name)
    if id == "mistral":
        from strands.models import CacheConfig
        from strands.models.mistral import MistralModel
        return MistralModel(**args, model_id=name, cache_config=CacheConfig(strategy="auto"))
    if id == "bedrock":
        from strands.models import CacheConfig
        from strands.models.bedrock import BedrockModel
        claude = {"max_tokens": 8000, "cache_config": CacheConfig(strategy="auto")} if "anthropic" in name else {}
        return BedrockModel(model_id=name, **claude)
    if id == "ollama":
        from strands.models.ollama import OllamaModel
        return OllamaModel(None, model_id=name, options={"num_ctx": int(os.environ.get("OLLAMA_CONTEXT_LENGTH") or CONTEXT)})
    from strands.models.openai import OpenAIModel
    return OpenAIModel(client_args={"base_url": os.environ["MODEL_URL"], "api_key": os.environ.get("MODEL_KEY") or "none"}, model_id=name)


def cached_apart(id):
    """Whether it counts the tokens read from its cache apart from the input. The others count them inside."""
    return id in ("anthropic", "bedrock")
