---
title: Something else is already said
summary: How whoever writes an article finds out that another piece says something different, and what each answer does.
also: [contradiction, conflict, duplicate, new version, override, same question, warning]
code: [desk/disagreeing.py, desk/disagreements.py, web/parts/disagree.tsx]
tests: [tests/test_disagreements.py]
calls: [desk/disagree_look, desk/disagree_answer, desk/disagree_back, desk/disagree_reply]
tables: [disagreement, disagreement_look]
settings: [disagree.ai, disagree.candidates, disagree.within]
commands: [measure_disagreements.py, measure_disagreements.py --model, measure_disagreements.py --parallel]
---
## In short

When you leave a field of an article, OntAll compares it with what is already said. If they do not agree, you see both sentences below the field and choose what to do. Until you answer, the draft cannot be sent to be signed.

## The problem it solves

Nobody remembers hundreds of articles. Somebody writes 90 days, and another article has said 120 for a year. Before, it was seen once both were published.

## How it works

| Step | Who does it | What it does |
|---|---|---|
| 1. Look | Code | Finds the pieces that talk most about the same: articles, products, services with their hours, reasons and rules |
| 2. Compare figures | Code | Two articles that are asked the same cannot give two figures of the same kind |
| 3. Read | The AI, if the company does not turn it off and there is a key of a model | Says if they answer the same question, and if they give the same facts |
| 4. Check | Code | Both sentences must be written as the AI copies them, in the same country, and with different figures |
| 5. Answer | A person | Chooses |

The AI only points out. It never corrects a text, and it cannot hide what code has seen.

### With what it compares

- Never with everything. The AI reads the 10 pieces most like what you write, and up to 10 more of the same topic. Your company can choose 5 or 20.
- Only with pieces that customers of the same country get.
- In the whole company, because two departments do not read each other. Your company can choose only the department of the piece. Then nobody is told of what does not agree with another department.

### What the AI says

| Same question? | Same facts? | What you read | What goes first |
|---|---|---|---|
| Yes | No | Same question, other facts | The new version |
| Yes | Yes | It is already said | Use the one that exists. It does not block |
| No | They clash in one | Two questions that share a fact | Keep both |
| No | They do not clash | Nothing | Nothing |

Sometimes code sees two figures, and the AI says why both can be true. A trace takes 2 working days, and one outside the euro area takes 10. Then you still see the notice, with “Both can be true”, but it does not stop you. Whoever signs reads it too. If the AI says nothing of that pair, or it is off, the notice stops the draft until you answer.

### What each answer does

| Answer | What you write | The other piece |
|---|---|---|
| What is published is right | It takes the published fact | It stays |
| **Make mine the new version** | It stops being an article apart | It takes your text and your questions. It keeps its history |
| Keep both, with yours | It stays | It takes your fact, in the same draft |
| **Both are right** | It stays, and you say what the difference is | It stays. Whoever signs has to agree |
| **I do not know, ask its owner** | The draft waits | Its owners are asked, in their inbox |

- Before a new version, you see which sentences would not be said any more. Tick the ones that have to stay.
- A country with a text of its own does not change, and the page says which ones.
- A new version is only for a new article against another article. A rule is changed in its own editor.
- An answer counts for those two sentences. If one of them changes, you are asked again.
- The figures are compared again just before publishing, because another draft may have been published first.

## An example

You write “You have 90 days from the charge”. The published article says “Up to 120 days from the charge”. You press **Make mine the new version**. That article changes in your draft, and yours is gone. Customers get 120 days until somebody signs.

## What it does not do

- With the AI off, or without a key, it only sees figures, and only in articles that are asked almost the same. It also takes some exceptions for a clash.
- It does not compare your draft with those of other people that are not published.
- It does not look when somebody changes a rule, a product or a service.
- It may miss some. Whoever signs still has to read.

## Where you see it

- In [Drafts](../screens/drafts.md), below the field, and in “Before somebody signs it”.
- In the [inbox](../screens/inbox.md) of the owners who are asked.
- In [the review](../screens/reviews.md), in “What did not agree”.
- In [Settings](../screens/settings.md): whether the AI looks, with how many pieces it compares, and whether only with those of the same department.

Two documents that do not agree are something else: see [Documents that contradict each other](clashes.md).

## For whoever maintains it

- `desk/disagreeing.py` has the rules, without the database or the model. `desk/disagreements.py` looks for the pieces, asks the AI and keeps the answers.
- `ask_model` is the only place that calls the model. The tests put a stand-in there.
- What code sees is not kept: `Look` works it out each time. `drafts.differs` gives it to `_signable`, so it stops the signature and the publication.
- `print_of` is what the AI read of two pieces. While it is the same, that pair is not paid again.
- The AI starts on, and each look costs a bit more than one cent with the usual model. Without a key it does not look, and nothing fails. Turn it off in Settings.
- `measure_disagreements.py` measures how often it is right, with 54 invented cases of an invented bank. With Claude Sonnet 5.6 it saw 31 of 32 clashes, and stopped somebody in 1 of 22 traps. It was one measure, and those cases had already been used to correct it. Measure it with articles of your own.
