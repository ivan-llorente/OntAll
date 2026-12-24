---
title: Bringing documents without order
summary: How the whole structure of a company comes out of a folder of documents.
also: [onboarding, import, ontology, bootstrap, new company, understand]
code: [bring.py, desk/understanding.py, desk/founding.py, desk/examining.py]
tests: [tests/test_bringing.py]
commands: [bring.py --weight, bring.py --countries, bring.py --languages, bring.py --tests, bring.py --no-run, bring.py --parallel, bring.py --owner, bring.py --yes, bring.py --accept-tests]
---
## In short

Before writing any answer, the departments, topics, concepts and countries are needed. The AI reads the documents and proposes them, and code checks that each one comes from some document. A person accepts the proposal. Then the pieces are written, and also tests that come from the documents.

## The problem it solves

Nobody has their documents ready for a machine. Asking a company to put everything in order before trying the product would be asking too much.

## How it works

1. **Gather.** It opens folders, files and Git repositories, and leaves out what is not text.
2. **Understand.** The AI proposes the structure. Code takes out what no document names.
3. **Accept.** A person reads the proposal, corrects it if they want, and says yes.
4. **Make the company**, if it does not exist. The texts that are the same everywhere are copied.
5. **Write** the pieces, as in [From documents to pieces](sources-extraction.md).
6. **Write tests** from the documents, without looking at the pieces.
7. **Ask the tests**, and say what failed.
### Why the tests come from the documents
If they came from the pieces, they would repeat their mistakes. This way, what is lost or changed on the way makes a test fail.

## An example

A shop has 60 files in Markdown. The proposal has 4 departments and 22 topics. The person joins two topics, says yes, and some minutes later has one draft for each topic and a list of tests.

## What it does not do

- It publishes nothing. The company can answer nothing until somebody signs.
- It does not turn a described rule into one that is checked. It lists them, for somebody to write their conditions.
- It does not connect with the systems of the company.

## Where you see it

- In the terminal, with `bring.py`. The first page of the web says the command.
- In [Bring a new company](../processes/bring-a-company.md), step by step.

## For whoever maintains it

| Option | What it does |
|---|---|
| `--weight` | How much the documents weigh: `rules`, `helps` or `signal` |
| `--countries`, `--languages` | Codes, if the documents do not say them |
| `--tests` | How many to write. 40<!-- = bring.TESTS --> without it |
| `--no-run` | Write the tests and do not ask them |
| `--parallel` | How many conversations at once |
| `--owner` | The name of whoever signs in a new company |
| `--yes` | Accept the proposal without asking |
| `--accept-tests` | The tests that were written begin to count |

- What the model answers is kept in `run/bring/`, so that the same command goes on.
- `understanding.py` proposes, `founding.py` writes the company and `examining.py` the tests.
