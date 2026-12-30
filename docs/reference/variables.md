---
title: Environment variables
summary: Every variable that changes how the program starts.
also: [env, environment, keys, api key, configuration]
---
## How to read it

They are put before the program starts, such as `export MODEL_PROVIDER=openai`. A key is never written in a file of the repository, which is public.

Each provider also reads its own variables, such as `AWS_REGION`, `AWS_PROFILE` or `OLLAMA_HOST`. How to choose a model is in [Use a real model](../guides/real-model.md).

## The list

| Variable | What it is for | Where it is read |
|---|---|---|
| `ANTHROPIC_API_KEY` | The key of Anthropic. | `assistant/providers.py` |
| `AWS_BEARER_TOKEN_BEDROCK` | A key of Amazon Bedrock, if you do not use your usual AWS credentials. | `assistant/providers.py` |
| `DATABASE_URL` | The address of the database. Without it, the one of Docker. | `assistant/db.py`, `pictures.py`, `server.py` |
| `GEMINI_API_KEY` | The key of Google Gemini. | `assistant/providers.py` |
| `INDEX_LIMIT` | Up to how many topics the assistant gets the whole map. 150 without it. | `assistant/knowledge.py` |
| `KNOWLEDGE` | The folder with the companies and the common files. Without it, the one of the repository. | `assistant/loading.py` |
| `MISTRAL_API_KEY` | The key of Mistral. | `assistant/providers.py` |
| `MODEL_ID` | Another model, instead of the usual one of the provider. | `assistant/providers.py`, `measure_disagreements.py` |
| `MODEL_KEY` | The key of that service, if it asks for one. | `assistant/providers.py` |
| `MODEL_PROVIDER` | Which provider answers: anthropic, openai, gemini, mistral, bedrock, ollama or compatible. | `assistant/providers.py` |
| `MODEL_URL` | Where the service is, for one compatible with OpenAI. | `assistant/providers.py` |
| `OLLAMA_CONTEXT_LENGTH` | How many tokens Ollama keeps. 32,768 without it. | `assistant/providers.py` |
| `OPENAI_API_KEY` | The key of OpenAI. | `assistant/providers.py` |
| `PULL_REQUEST` | The description of a pull request. Only GitHub sets it, to check the documentation. | `docs.py` |
