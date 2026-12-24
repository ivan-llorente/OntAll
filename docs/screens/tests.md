---
title: Tests
summary: The questions that the experiments ask, and what each reply has to say to pass.
also: [questions, evaluation, critical, reserved, examples, conditions, test case]
pages: [tests]
calls: [desk/test_list, desk/test_get, desk/test_try, desk/test_save, desk/test_propose, desk/test_retire, desk/test_new, desk/test_sign, desk/item_mark, desk/critical_agree]
settings: [tests.critical_blocks, tests.hide_reserved]
tables: [test_item, test_mark]
code: ["web/app/(staff)/tests/page.tsx", "web/app/(staff)/tests/[test]/page.tsx", "web/app/(staff)/tests/new/page.tsx", "web/app/(staff)/tests/form.tsx", "web/app/(staff)/tests/shared.tsx", desk/correcting.py, desk/reserved.py, items.py, wording.py]
tests: [tests/test_correcting.py]
---
## In short

Each test is a question, as a customer would write it, and what the reply has to say. Here you write new ones and correct those that are wrong. Correcting a test is the easiest way of turning a failure into a pass, so the page shows what would change before you save.

## Who can open it

Everybody with a permission in the company can read the tests, except the reserved ones. You arrive from **See the tests** in [Experiments](experiments.md).

- **Quality** changes how a test is written, withdraws questions and writes new ones.
- **The owner of the piece** changes the fact that a test asks for.
- **Quality, Risk and independent control** read the reserved questions.

If a company has nobody in Quality, the owner of the piece does its part.

## What you see

### All the tests

<!-- tests.table -->Each row has the question, its country and language, what it looks for and its state. <!-- tests.search -->**Look for a test** finds by words, country, “critical” or “reserved”.

- <!-- tests.marks -->“Critical” has its reason, such as a scam or a life at risk. “Reserved” is a question that few people read.
- <!-- tests.reserved -->A line says how many reserved questions there are, and how many topics have enough: the aim is 2<!-- = desk.reserved.AIM --> for each one.

### One test

<!-- test.parts -->A test has three parts, and each one belongs to somebody:

| Part | What it is | Who can change it |
|---|---|---|
| The form | How it looks for the answer: words or figures | Quality |
| The fact | What is true, such as “14 days” | An owner of the piece, with the source |
| The question | What the customer asks | Nobody. It is withdrawn, and another one is written |

<!-- test.versions -->At the end are its versions, with who wrote each one and who answered.

## What you can do

### Correct a test

| On the screen | What happens | Who may | Can it be undone? |
|---|---|---|---|
| **Add a condition** <!-- test.conditions --> | Says what the reply has to say or must not say: a figure with its unit, or words. A figure can also be accepted in words. | Quality, or the owner for the fact | Yes, before you save |
| **Propose** <!-- test.propose --> | The AI proposes a form, and you read it. The page says the price before. **It costs money.** | Quality | Yes, before you save |
| **Add a good reply**, **Add a bad one** <!-- test.examples --> | The test must accept the good ones and refuse the bad ones. If not, it cannot be saved. | Whoever corrects it | Yes, **Remove** |
| **Add it as a bad one** <!-- test.made --> | Adds a wrong reply that the program made from the good one, with another figure or unit. | Whoever corrects it | Yes, **Remove** |
| **One is wrong** <!-- test.replies --> | The page shows the saved replies that would change from wrong to right, or the opposite. If one should not change, add it as an example. | Whoever corrects it | Yes |
| **Save**, **They are correct, save** <!-- test.save --> | Keeps the new form, with what was wrong. Sometimes it waits for another person, and the page says who. | Whoever corrects it | Yes, correct it again |
| **Withdraw the question**, **Withdraw it** <!-- test.withdraw --> | It no longer runs. **Write a new question from this one** begins another. | Quality | No, but you can write it again |
| **Save the marks** <!-- test.marks --> | Marks it as critical, with its reason, or as reserved. | Quality and Risk | Yes |

<!-- test.fact -->Changing the fact needs its source, and another person has to accept it. The page notices by itself when a change of the form changes the fact.

<!-- test.began -->If you come from a failure, the page says whether the reply that began it all passes with the new form.

### Accept what another person wrote

| On the screen | What happens | Who may | Can it be undone? |
|---|---|---|---|
| **Accept it** <!-- test.accept --> | The new test runs from now on. Earlier runs keep the one that they used. | Whoever the page names, never who wrote it | Yes, with another correction |
| **Do not accept it** | The test stays as it was. Whoever wrote it reads why. | The same | Yes, it can be written again |
| **Take it back** | The change is withdrawn before anybody answers. | Whoever wrote it | Yes, write it again |
| **I have reviewed them: they are critical** <!-- tests.review --> | The critical questions that the files propose begin to count. | An owner | Quality or Risk can take the mark off |

### Write a new question

<!-- tests.new-link -->**Write a new question** opens the form. Only Quality can.

1. <!-- test-new.question -->Write it as a customer would, in 300 letters at most. If you come from a conversation, choose what the customer wrote and take out any personal data.
2. <!-- test-new.place -->Choose the country, the language, the topic and the card that answers.
3. <!-- test-new.reserved -->Mark it as **Reserved** if nobody who writes content should read it.
4. <!-- test-new.form -->Say what the reply has to say, with examples, as in any test. **Propose** asks the AI, and costs money.
5. <!-- test-new.save -->Press **Save and ask somebody to accept it**. Until then it does not run.

None of this changes the content or what customers get.

## States and messages

| State of a test | What it means |
|---|---|
| Runs | The experiments ask it. |
| Waits to be accepted | Another person has to accept it. If it is a correction, the earlier test goes on running. |
| Not accepted | Somebody refused it, and said why. |
| Withdrawn | It does not run any more. Earlier runs still show it. |
| Did not go on | Whoever wrote it took it back. |

| What you read | What it means |
|---|---|
| “This changes the fact that the test asks for” | It needs the source, and another person. Only an owner can do it. |
| “You have taken part in the draft…” | You are changing the content of that topic, so another person has to accept your correction. |
| “… seems to have an email address. Take it out” | A customer's data must not be in a question or an example. |
| “Somebody has changed this test meanwhile.” | Press **See how it is now** and look at it again. |

## What happens next

The next experiment uses the new test. If a critical question gets worse with a draft, that change cannot be signed, unless your company has chosen in Settings to ask for a reason.

## Common questions

### Why can I not mark a result as right?

Because the result is what happened. If the reply was right and the test said no, correct the test. Then every later run is judged in the same way.

### Why are some questions hidden from me?

So that nobody writes only to pass them. If a change does well with the questions that its author knows and badly with the reserved ones, something is wrong.

### Which questions should be critical?

Those where a mistake does real harm: scams, a life at risk, money and taxes.

## For whoever maintains it

- The questions of the files come in with `load.py`, from `questions.yaml`, `cases.yaml`, `conversations.yaml` and `critical.yaml` of each company. What is written here is kept in the database, one version after another.
- `items.py` checks a reply. `wording.py` finds figures and units in every language, with `knowledge/units.yaml`.
- `changes_fact()` in `desk/correcting.py` decides whether a correction changes the fact. Being stricter is not changing it.
- `desk/reserved.py` hides the reserved questions in every report. Any new reply with a test question has to go through it.
