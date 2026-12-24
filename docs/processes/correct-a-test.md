---
title: Correct or write a test
summary: How to change what a test asks for without making it useless.
also: [question, evaluation, critical, reserved, accept, false failure]
code: [desk/correcting.py, items.py, wording.py, "web/app/(staff)/tests/[test]/page.tsx", "web/app/(staff)/tests/form.tsx"]
tests: [tests/test_correcting.py, tests/test_results.py]
---
## In short

A test asks a question and says what a good reply must have. If it refuses a good reply, correct its form. You give good and bad replies, and the page checks that it tells them apart. To change the fact, its owner and a source are needed, and another person accepts it.

## When it begins

- A reply is right and the test does not pass.
- The company changed something, and the test asks for the old thing.
- Customers ask something that no test asks.

## The way

| Step | Who | Where | Do customers notice? |
|---|---|---|---|
| 1. Say what is wrong | Quality for the form, the owner for the fact | The page of the test | No |
| 2. Give good and bad replies | The same person | The same page | No |
| 3. Look at the replies that change | The same person | The same page | No |
| 4. Accept it, if it is needed | Another person | The same page, or their inbox | No |

## Step by step

### 1. Say what is wrong
| You change | Example | Who |
|---|---|---|
| The form | It also accepts “fourteen days” | Quality |
| The fact | It is not 14 days any more, but 30 | The owner, with the source |

The page notices by itself if a change of the form changes the fact.

In the box of a figure, write decimals with a dot and thousands without anything: 26.375 for 26.375 %, and 1000 for 1,000 €. The replies may write it as each language does.
### 2. Give good and bad replies
The test has to accept all the good ones and refuse all the bad ones. The program makes some bad ones for you, with another figure or another unit. While it does not tell them apart, it cannot be saved.
### 3. Look at the replies that change
You see the replies of earlier experiments that would go from wrong to right, or the opposite. Read them. If one should not change, add it as an example.
### 4. Another person accepts it
It is needed if the fact changes, if you are changing the content of that topic, or if the question is new. The page says who. Until then the earlier test runs.
### Write a new one
Press **Write a new question** in [Tests](../screens/tests.md). Only Quality can. Write it as a customer would, without personal data.

| Mark | What it does |
|---|---|
| Critical | If a draft makes it worse, that draft cannot be sent to be signed |
| Reserved | Whoever writes content cannot read it, so that nobody writes only to pass it |

## Where it can turn off

| What happens | What to do |
|---|---|
| The new form also accepts a wrong reply. | It cannot be saved. Ask for something more exact. |
| You wrote content of that topic. | Another person has to accept your correction. |
| The question has the data of somebody. | Take it out. The page refuses what looks like an email or a number of an account. |
| The question makes no sense any more. | **Withdraw the question**. Earlier runs keep it. |

## How it ends

The next experiments use the new test. The results of before never change: each one keeps the test with which it was made.

## Time limits

| What | How long |
|---|---|
| To accept it | No limit. The earlier test goes on meanwhile |

## For whoever maintains it

- `items.py` keeps the tests and their versions. `wording.py` decides whether a text says a figure, also in words and in nine languages.
- `desk/correcting.py` shows at most 30<!-- = desk.correcting.KEPT --> saved replies.
- Tests come from the files of the company the first time. After that, what is in the database counts.
