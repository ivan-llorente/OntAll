---
title: From a failed test to its fix
summary: How to find where a reply went wrong, who has to correct it and how to close it.
also: [evaluation, experiment, failure, diagnose, cause, regression]
code: [failures.py, diagnosis.py, desk/failing.py, "web/app/(staff)/experiments/[experiment]/[question]/page.tsx", "web/app/(staff)/experiments/[experiment]/[question]/causes.tsx", "web/app/(staff)/experiments/[experiment]/[question]/checks.tsx"]
tests: [tests/test_failing.py, tests/test_diagnosis.py]
---
## In short

Open the failure and say if the reply is correct for the customer. If it is, the test is wrong. If it is not, the page shows in which part of the system it broke. You choose the cause, and the failure goes to whoever can correct it. It closes when the question passes several times.

## When it begins

Somebody ran the tests in [Experiments](../screens/experiments.md), or from the terminal, and one did not pass. Running them costs money.

## The way

| Step | Who | Where | Do customers notice? |
|---|---|---|---|
| 1. Read the failure | Quality, or the owner | The page of the failure | No |
| 2. Say if the reply is correct | The same person | The same page | No |
| 3. Choose the cause | The same person | The same page | No |
| 4. Correct it | Whoever has it | A draft, or the test | **Yes, if a draft is signed** |
| 5. Confirm it | Quality, or who has it | The same page | No |

## Step by step

### 1. Read the failure
Begin with those that fail every time. You see what was asked, what was expected, what the assistant said and the way that it took. The page marks where it broke.
### 2. Is it correct for the customer?
| Your answer | What comes next |
|---|---|
| **Yes** | The test is too strict. [Correct the test](correct-a-test.md). |
| **No** | Go on with the cause. |
| **I do not know** | Ask the owner, or ask for a reading by somebody who speaks the language. |
### 3. Choose the cause
| Where it broke | Who gets it |
|---|---|
| Another topic opened | The owner of the topic |
| The article does not say it, or says it badly | The owner of the article |
| A rule or a link is wrong | The owner of that piece |
| The assistant had the right text and did not say it | Whoever maintains the assistant |

If you are not sure, repeat the question. “Opening the right topic” and “With this card only” say whether the topic or the neighbours are the problem. They cost money.
### 4. Correct it
If it is of the content, **Create a draft** begins [a change](change-an-answer.md). With **Check it**, you see for free whether the saved reply passes with the test as it is now.
### 5. Confirm it
After it is published, run the tests again. If the question passes, press **Confirm that it is solved**: it is asked several times.

## Where it can turn off

| What happens | What to do |
|---|---|
| It only fails sometimes. | Compare a reply that passes with one that does not. Often the text admits two readings. |
| “No answer” | The provider of the model failed. It is not a failure: run it again. |
| The failure is not yours. | **It is not mine**, with a reason. Quality gets it back. |
| It passes, but the content is still in a draft. | It does not count as solved until it is published. |

## How it ends

The failure closes when it passes in a later experiment and each time that it is repeated on purpose. It can be closed by hand, with a reason. If it fails again, another one is opened.

## Time limits

| What | How long |
|---|---|
| To look at it | None |
| Repetitions of what fails | 5<!-- = settings.tests.repeat_failure -->, unless the settings say another figure |

## For whoever maintains it

- `diagnosis.py` says where it broke from what the run left, without a model. It says apart what is proved and what is only likely.
- `failures.py` opens the failures at the end of each run: one for each test, whatever the number of runs.
- The person who maintains the assistant is `maintainer` in `settings.yaml` of the company.
