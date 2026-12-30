---
title: Tests
summary: How it is known whether the assistant answers well, and what a test looks at.
also: [evals, benchmark, regression, experiments, questions, quality gate]
code: [evaluate.py, experiments.py, items.py, wording.py, desk/full_check.py, desk/reserved.py]
tests: [tests/test_results.py, tests/test_full_check.py, tests/test_poc.py]
commands: [evaluate.py, evaluate.py --only, evaluate.py --limit, evaluate.py --parallel, evaluate.py --note, evaluate.py --model, evaluate.py --no-repeat, evaluate.py --release, evaluate.py --history, evaluate.py --import]
---
## In short

A test asks the real assistant something and code checks the reply: which topic opened, which figures it says and what must never appear. It uses no model to judge. What fails is repeated, to know if it always fails. The same tests are asked before a change is signed.

## The problem it solves

An assistant can answer well today and badly tomorrow with the same text. Reading some replies by hand proves nothing, and asking another AI if they are right adds another doubt.

## How it works

| Kind of test | What it checks |
|---|---|
| Questions | The topic, the piece, the language and what the reply says |
| Requests to act | What the gate decides, and whether the action is asked for |
| When a person comes in | Whether the conversation passes, and to which team |
### What the reply has to say
A figure with its unit, or some words. “14 days”, “fourteen days” and “catorce días” are the same. “14 months” is not.
### The marks of a test
- **Critical**: if it gets worse, the change cannot be sent to be signed.
- **Reserved**: whoever writes content cannot read it, so that nobody writes only to pass it.
### Before signing
The full check asks all the tests several times, with the draft and without it. It says what gets better, what gets worse and what is not clear.
### What is not counted as a failure
If the provider of the model does not answer, the test has no result. If the piece is not in that release, it is not checked.

## An example

A draft changes the text of a fee. The full check asks each test 3<!-- = settings.tests.repeat_check --> times with each version. A question about another topic passed all of them before and now passes one. The page shows it, and the author has to correct it or say why it is accepted.

## What it does not do

- It does not judge the tone, or whether the reply is kind. The page offers some replies for a person to read.
- It does not see that an article is wrong, if the test was written from that article. The [invented customers](invented-customers.md) compare it with its source, and there a model does judge.
- It does not say anything about what nobody asks. Write tests with the questions of real customers.

## Where you see it

- In [Experiments](../screens/experiments.md) and [Tests](../screens/tests.md).
- In the [draft](../screens/drafts.md), with the full check.

## For whoever maintains it

| Option of `evaluate.py` | What it does |
|---|---|
| `--only` | Only one kind: `questions`, `cases` or `conversations` |
| `--limit` | Only that many, spread over all of them |
| `--parallel` | How many conversations at once |
| `--note` | A note for the history |
| `--model` | Another model, to compare it |
| `--no-repeat` | It does not repeat what fails |
| `--release` | With another release, such as a draft |
| `--history` | Lists the runs, without calling the model |
| `--import` | Brings the runs of a folder of files |

- `items.py` keeps each version of each test, and `experiment_result` with which one each reply was checked.
- `wording.py` reads figures and words in nine languages, with `knowledge/units.yaml`.
- Some languages write thousands with a dot, and others with a comma. `wording.py` does not look at the language, but at the figure. With three digits after the only dot or comma, they are thousands: 1.000 € and 1,000 € are a thousand euros. They are decimals in a percentage and after a 0: 26.375 % and 26,375 % are a bit more than 26 %.
- Anything that shows a test asks `desk/reserved.py` first.
