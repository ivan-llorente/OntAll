---
title: Where a failure broke
summary: How code says in which part of the system a test failed, without asking a model.
also: [root cause, layer, debugging, failure analysis, why]
code: [diagnosis.py, failures.py, desk/failing.py]
tests: [tests/test_diagnosis.py, tests/test_failing.py]
tables: [failure, check_reason]
---
## In short

When a test does not pass, code goes through each part of the system in order, with what the run left written. It says which one broke first and what would correct it. It says apart what is proved and what is only likely. A person confirms the cause.

## The problem it solves

“The reply is wrong” does not say what to do. The article may be right, and the topic not. Correcting the text would be a waste of time, or would make it worse.

## How it works

| Part | What it is asked | What would correct it |
|---|---|---|
| Noticing signals | Did the model see the sign? | The words of the rule |
| Passing to a person | Did code pass it? | The rule |
| What the country has | Does the piece exist there? | The piece |
| The ontology | Do the links lead from the topic to the piece? | The links |
| Choosing the topic | Did the right one open? | The description of the topic |
| The content | Does the piece say it? | The text |
| Writing the answer | Did it say what it had in front? | The instructions or the model |
| Choosing the action | Did it ask for the right one? | The name of the action |
| The rules of the action | Did the gate decide what was expected? | The policy |
| The language | Is it that of the customer? | The instructions or the model |
| The test | Does it look for the right thing? | The test |

If more than one broke, all of them are listed. The first one is shown as the cause, because the others often come from it.
### Making sure
Three checks repeat the question in other conditions: opening the right topic by hand, giving only the right piece, or looking at the text again. The first two call the model and cost money.
### Several models
If the same test fails with all the models, the cause is probably in the content. If it fails with only one, it is probably the model.

## An example

The test expects “56 days”. The assistant opened the topic, the article says 56 days, and the reply says “you can return it”, without the figure. The parts before are right, so it broke in writing the answer. Nobody has to touch the article.

## What it does not do

- It does not correct anything by itself.
- It cannot say what the model was thinking. It only knows what it read, asked for and wrote.

## Where you see it

- In [Experiments](../screens/experiments.md), for each failure and all together.
- In [From a failed test to its fix](../processes/failed-test-to-fix.md).

## For whoever maintains it

- `LAYERS` in `diagnosis.py` has the parts, in order. `one` looks at one result, and `summary` at a whole experiment.
- It reads the pieces by their kinds and links, so it is the same for any company.
- `failures.follow` opens a failure for each test that did not pass, or joins it to the one that is open.
