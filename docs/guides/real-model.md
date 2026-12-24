---
title: Use a real model
summary: How to choose who gives the model, which variables to set, and how to know whether it is good enough.
also: [provider, vendor, anthropic, openai, gemini, mistral, bedrock, ollama, local, api key, openrouter, llm, cost]
code: [assistant/providers.py]
tests: [tests/test_providers.py, tests/test_models.py]
variables: [ANTHROPIC_API_KEY, OPENAI_API_KEY, GEMINI_API_KEY, MISTRAL_API_KEY, AWS_BEARER_TOKEN_BEDROCK, MODEL_PROVIDER, MODEL_ID, MODEL_URL, MODEL_KEY, OLLAMA_CONTEXT_LENGTH]
---
## In short

Set the variables of one provider and start the server. The content, the rules and the tests are the same with any of them. Then ask it a few tests before you trust it.

## When to use it

- The first time, because nobody answers without a model.
- To try another provider, or to compare two.

## Steps

1. Choose a row, and set its variables in the terminal:

| Provider | What to set | Usual model |
|---|---|---|
| Anthropic | `ANTHROPIC_API_KEY` | `claude-sonnet-5-6` |
| OpenAI | `OPENAI_API_KEY` | `gpt-6.2-sol` |
| Google Gemini | `GEMINI_API_KEY` | `gemini-3.8-flash` |
| Mistral | `MISTRAL_API_KEY` | `mistral-large-4` |
| Amazon Bedrock | `MODEL_PROVIDER=bedrock`, `AWS_REGION`, and your usual credentials or `AWS_BEARER_TOKEN_BEDROCK` | `global.anthropic.claude-sonnet-5-6` |
| Ollama, on your computer | `MODEL_ID=ollama/qwen3`, or another that you have. `OLLAMA_HOST` if it is on another machine | None |
| One compatible with OpenAI | `MODEL_PROVIDER=compatible`, `MODEL_URL`, `MODEL_ID`, and `MODEL_KEY` if it asks for one | None |

2. Start the server in that same terminal: `uv run python server.py`. Its first line says which model it uses.
3. Ask a few tests. It costs money, unless the model is on your computer:

```
uv run python evaluate.py --limit 3
```

### Good to know
- **With several keys**, the first of the table goes, unless `MODEL_PROVIDER` says another.
- **`MODEL_ID` changes the model.** If its name does not begin as those of its provider, put the provider in front, as in `bedrock/eu.amazon.nova-pro-v1:0`.
- **It has to know how to call tools.** All that the assistant does goes through them. Many small models fail at that.
- **Ollama keeps 32,768<!-- = assistant.providers.CONTEXT --> tokens**, because with fewer the rules do not fit. `OLLAMA_CONTEXT_LENGTH` changes it.
- **What leaves your computer**: what the customer writes, the content and the customer's data. It goes to the provider that you choose, and to nobody else.
- **What is proved**: only Anthropic or OpenAI have been used with a real model, in a first partial run. The others are tested against a simulated service.

### Compare two
In [Experiments](../screens/experiments.md) you can choose the model of each run, and see two side by side. The chat goes on with its own.

### Add a provider
1. Write a line in `PROVIDERS`, in `assistant/providers.py`. It is the only file that knows them.
2. If Strands has a class for it, add its case in `make_model`.
3. Add its tests, its row in this page and, if it has a key, its variable.

## How to know that it worked

- The server writes the model that you wanted, without `is not set`.
- The tests pass. [Tests](../mechanisms/evaluation.md) says how to read them.

## How to go back

Take the variables away, as in `unset MODEL_PROVIDER`, or put the earlier ones, and start the server again. The conversations go on: they are in the database, and not in the model.
