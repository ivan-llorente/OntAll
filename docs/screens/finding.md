---
title: How topics are found
summary: Test whether the assistant opens the right topic when customers say things in their own words.
also: [phrases, retrieval, topic selection, wrong topic, search, languages]
pages: [finding]
calls: [desk/finding_table, desk/finding_topic, desk/finding_run, desk/finding_stop, desk/phrase_add, desk/phrase_set, desk/phrase_suggest]
tables: [phrase, finding_run, finding_result, finding_seen]
code: ["web/app/(staff)/finding/page.tsx", "web/app/(staff)/finding/[topic]/page.tsx", "web/app/(staff)/finding/shared.tsx", desk/finding.py, desk/runs.py]
tests: [tests/test_finding.py]
---
## In short

A good answer is worth nothing if the assistant opens another topic. This page asks the same thing in many ways and languages, and looks only at which topic opens. It works with what customers get now or with a draft.

## Who can open it

Everybody with a permission in the company can read the results. To run a test or to write phrases you need permission to propose articles.

## What you see

### Every topic

- <!-- finding.content -->**Content to test**: what is published, or a draft.
- <!-- finding.results -->A row for each topic, from worst to best: how many phrases open it, and what opens in its place.
- <!-- finding.suspicious -->**Suspicious word**: a word that attracts phrases of other topics. It is confirmed by removing it in a draft and testing again.

### One topic

- <!-- finding.phrases -->Its phrases, with the language, the country and the topic that each one opened.
- The phrases that the AI has suggested. They do not count until somebody keeps them.
- <!-- finding.assistant -->What the assistant sees when it chooses: only those lines, among those of the other topics.

## What you can do

| On the screen | What happens | Who may | Can it be undone? |
|---|---|---|---|
| “Test” a department, all the topics or one <!-- finding.run --> | Asks each phrase to the model. The button says how many there are and about how much it costs. | Whoever may propose articles | What was asked is paid |
| **Stop** <!-- finding.progress --> | Ends the test. What was done is kept. | The same | Test again |
| “Tell them apart”, “Improve the description” <!-- finding.fix --> | Opens a draft of the topic, with the other one beside it if there is one. | Whoever may change the topic | Yes, discard the draft |
| “Write phrases for this topic” <!-- finding.suggest --> | The model writes phrases as customers would. It costs money, and the button says about how much. | Whoever may propose articles | Yes, remove them |
| **Keep**, **Correct**, **Remove** <!-- finding.edit --> | Decides on each phrase. Those of the tests can only be removed. | Whoever may propose there | Yes, **Undo** after removing |
| **Add** <!-- finding.add --> | Adds your phrases, one on each line, with their country and language. You can say which article should answer. | Whoever may propose there | Yes, remove them |

Write phrases as customers said them. The page refuses emails and numbers of accounts, cards or telephones.

## States and messages

| What you read | What it means |
|---|---|
| **Right** | The right topic opened. |
| **Wrong** | Another topic opened. |
| **Opens too many** | It opened 3<!-- = desk.finding.TOO_MANY --> topics or more. That is not choosing. |
| **Opens none** | It answered or asked without opening any. |
| **Not tested** | Nobody has asked it with this content and this model. |
| **No result** | The model failed. Test it again. |
| “Another test is running” | There can be only one at a time. |

## What happens next

If the draft finds the topic better and no neighbour gets worse, ask for its signature in the draft. The [versions](versions.md) of the topic will say whether it helped.

## Common questions

### Why are the results of another model not mixed?

Each model chooses in its own way. If the model of the chat changes, the phrases have to be asked again.

### Does it answer the customer in this test?

No. It stops when it opens a topic, so it is much cheaper than a whole question.

## For whoever maintains it

- `desk/finding.py` lets the model use only the tools that read. A run ends after 4<!-- = desk.finding.CALLS_TO_OPEN --> calls without opening a topic.
- Results are kept by the text that the model saw, so what has not changed is not asked again.
- `PERSONAL` in the same file has what cannot be in a phrase.
