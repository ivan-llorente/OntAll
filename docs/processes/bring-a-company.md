---
title: Bring a new company
summary: From a folder of documents without order to an assistant that can answer with them.
also: [import, onboarding, new company, ingest, own documents, folder, repository]
code: [bring.py, desk/founding.py, desk/understanding.py, desk/examining.py]
tests: [tests/test_bringing.py]
commands: [bring.py]
---
## In short

One command reads your documents, wherever they are, and proposes how to organise them. You read the proposal and say yes. It writes drafts of the answers and tests to check them. Then you correct and sign them on the web. It costs money, and it publishes nothing.

## When it begins

You want to try the product with the documents of your company. They can be folders, files or a Git repository, without any order.

It needs the key of a model, and somebody who can use the terminal.

## The way

| Step | Who | Where | Do customers notice? |
|---|---|---|---|
| 1. Run the command | Whoever has the server | The terminal | No |
| 2. Read the proposal and say yes | Somebody who knows the company | The terminal, or its file | No |
| 3. Correct the drafts | The owner of each topic | Sources | No |
| 4. Look at the tests | Quality | Tests and Experiments | No |
| 5. Sign | Another person | The review | **Yes, when it is signed** |

## Step by step

### 1. Run the command
```
uv run python bring.py my-shop ~/docs
```

`my-shop` is the name of the company. If it does not exist, it is made. Before it goes on, it says how many documents it found and how much they weigh.

It has more options, such as the countries or how many tests to write. `uv run python bring.py --help` lists them.
### 2. Read the proposal
It has the departments, the topics, the concepts and the countries that the AI saw in the documents. It is in a file, so you can correct it before you say yes.

Here you also say how much the documents weigh, as in [Sources](../screens/sources.md).
### 3. Correct the drafts
There is one draft for each topic, with the passage that proves each sentence. Go on from step 4 of [From a document to a published answer](document-to-answer.md).
### 4. Look at the tests
The tests are written from the documents and not from the drafts. So, if something is lost on the way, a test fails. The command asks them, unless you say no.

Read the failures in [Experiments](../screens/experiments.md). If the tests are right, accept them:

```
uv run python bring.py my-shop --accept-tests
```
### 5. Sign
Until somebody signs, customers get nothing. Nobody signs what they wrote, so the company needs two people at least. See [Give access](give-access.md).

## Where it can turn off

| What happens | What to do |
|---|---|
| The proposal is wrong. | Say no, correct the file and run the same command again. |
| It stops halfway. | Run the same command. It goes on, and does not pay twice for what is done. |
| The documents contradict each other. | [Choose which one is right](documents-that-disagree.md). |
| The documents describe rules or actions. | They are listed at the end. The assistant does not do them until somebody [writes their conditions](change-a-rule.md) and connects the system. |
| A document cannot be read. | The command says which one and why, and goes on with the rest. |

## How it ends

The company is in the list of the chat, with its first answers published. From then on it is changed from the web, like any other.

## Time limits

| What | How long |
|---|---|
| How long it takes | It depends on the documents and on the model. The command says how it goes |
| What fits in one run | 5,000<!-- = bring.FILES --> files |
| Tests that it writes | About 40<!-- = bring.TESTS -->, unless you ask for another number |

## For whoever maintains it

- `desk/understanding.py` makes the proposal, `desk/founding.py` the files of the company, and `desk/examining.py` the tests.
- The proposal is in `run/bring/my-shop/proposal.yaml`. That folder does not go in the repository.
- Code checks that each part of the proposal comes from some document. What has no proof is left out.
