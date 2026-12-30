---
title: Invented customers
summary: How a draft is tried before customers get it, by comparing the replies with what its source says.
also: [synthetic customers, simulation, rehearsal, try, eval, wrong figure, forgotten condition]
code: [desk/rehearsing.py, desk/inventing.py, desk/rehearsals.py, desk/runs.py, web/parts/invented.tsx]
tests: [tests/test_rehearsals.py]
calls: [desk/rehearsal_get, desk/rehearsal_start, desk/rehearsal_stop, desk/rehearsal_answer, desk/rehearsal_confirm, desk/rehearsal_reply]
tables: [rehearsal, rehearsal_facts, rehearsal_run, rehearsal_talk, rehearsal_confirmed]
settings: [rehearsal.starts, rehearsal.rounds, rehearsal.cap]
---
## In short

When you write an article, invented customers ask the assistant about it, with your draft. What they have to be told comes from the source, not from what you wrote. If one does not get the right answer, the draft cannot be sent to be signed until somebody says what to do.

## The problem it solves

An article can forget a condition or copy a figure wrong. The other tests ask whether the assistant says what the article says. If the article is wrong, they pass. A real customer would find it after it is published.

## How it works

| Step | Who does it | What it does |
|---|---|---|
| 1. Read the source | The AI, and code checks it | Takes out each fact. Its words must be in the source as they are, or the fact is dropped |
| 2. Choose who asks | Code | One customer for each fact, in a country where the answer changes, and one more for each country with its own text |
| 3. Give them a voice | The AI | Writes what each one wants, and what they only say later |
| 4. Talk | The assistant and an invented customer | A short conversation with the draft, as it would be once published |
| 5. Compare | The AI, and code decides | Looks for what is missing, what is against the source and what nothing written says |
| 6. Answer | A person | Corrects the text, or says why it is fine |

The AI only points out. It does not correct the text, and it signs nothing.

### When they ask

- **The short round** starts by itself a moment after you stop writing. Only the customers of figures, conditions and countries ask, once each.
- **The full round** starts when you ask for a signature. All of them ask, 3<!-- = settings.rehearsal.rounds --> times each. If all goes well, the request is sent by itself.
- A customer who fails once counts as a failure. A mistake that only comes up sometimes also reaches customers.
- What was asked still counts while the article, its topic, its source and the model are the same. Only the rest is asked again.

### What each answer does

| Answer | What happens |
|---|---|
| **Correct the text** | You go to the article. The customers of what you changed ask again |
| **The customer is wrong** | You say why. Whoever signs has to agree |
| **I accept it** | The same. It is not possible with a figure, nor in topics of scams or money |
| **I do not know, ask its owner** | It goes to their inbox. The draft waits |

If you change the text, **I accept it** is asked again. **The customer is wrong** stays, because it is about the source.

### If there is no source to read

Nothing says what is right, so nobody asks. You look at each figure and condition and confirm them. Whoever signs sees that they were not checked with a source.

### What it costs

Each conversation calls the model. The page says what the draft has spent and what the next round would cost. If it would go over the limit of the company, it does not start, and its author decides. The limit begins at $25<!-- = settings.rehearsal.cap --> for each draft.

## An example

The source says that the charge day can be moved once a year, if no instalment is unpaid. You write “You can move it once a year”. An invented customer who missed a payment asks, and the assistant says yes. You read the conversation beside the sentence of the source, and add the condition.

## What it does not do

- It does not prove that there are no mistakes. It finds some of them.
- If the source is wrong, it does not know it.
- It only tries articles. It does not try rules, actions or fixed texts.
- It does not look for other articles that say something different. [Something else is already said](disagreements.md) does.
- It may point at an article that is right. That is why a person can say that the customer is wrong.

## Where you see it

- In [Drafts](../screens/drafts.md), in **With invented customers**.
- In [the review](../screens/reviews.md), with the same name.
- In the [inbox](../screens/inbox.md) of the owners who are asked, and in yours if a request was not sent.
- In [Settings](../screens/settings.md): when they start, how many times they ask and how much they may cost.

The other tests are in [Tests](evaluation.md).

## For whoever maintains it

- `desk/rehearsing.py` has the rules, without the database or the model. `desk/inventing.py` has what the model is told. `desk/rehearsals.py` joins them.
- `look` works out what counts now. A result carries the `print` of all that it depends on, so nothing has to be cleaned.
- `rehearsals.ready` gives `signing` the reasons that stop the signature. `signing.ask` starts the full round if `complete` says no.
- What whoever signs reads is kept in `signature_request.rehearsal` when it is sent.
- They wait in a line of their own, `runs.wait`. They do not take the turn of the tests that somebody starts by hand.
- The tests put a stand-in in the place of the model. The words of the prompts were measured with a real one, so measure again if you change them.
