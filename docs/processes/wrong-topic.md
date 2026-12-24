---
title: Customers do not reach the right topic
summary: What to do when the answer exists but the assistant opens another topic.
also: [retrieval, not found, confused topics, description, finding, misunderstood]
code: [desk/finding.py, desk/suggesting.py, "web/app/(staff)/finding/page.tsx", "web/app/(staff)/finding/[topic]/page.tsx"]
tests: [tests/test_finding.py, tests/test_suggestions.py]
---
## In short

The assistant chooses a topic by reading its description. If it opens the wrong one, the answer may be perfect and customers will not get it. Test the topic with phrases of customers, make the descriptions different, and test again. Then somebody else signs.

## When it begins

- [What to fix](../screens/quality.md) shows questions that the assistant did not understand.
- A test fails, and the page says that it broke when the topic was chosen.
- The [topic map](../screens/topics.md) says that two topics are too alike.

## The way

| Step | Who | Where | Do customers notice? |
|---|---|---|---|
| 1. Test the topic | Whoever may write articles | How topics are found | No |
| 2. See where it goes wrong | The same person | The same page | No |
| 3. Change the description | Whoever may change the topic | The draft | No |
| 4. Test again and ask for a signature | The same person | The draft | No |
| 5. Sign | Another person | The review | **Yes, when it is signed** |

## Step by step

### 1. Test the topic
In [How topics are found](../screens/finding.md), choose the topic and test it. Each phrase is asked to the model, and it costs money.

If there are few phrases, write more as customers said them, or ask the AI for some and decide on each one.
### 2. See where it goes wrong
| What you read | What it means |
|---|---|
| **Wrong** | Another topic opened. The page says which. |
| **Opens too many** | The descriptions do not help to choose. |
| **Opens none** | The assistant did not see that any of them was about it. |
### 3. Change the description
“Tell them apart” opens a draft with the two topics side by side. Say in each one what it is for and what belongs to the other. Use the words of customers.

If a word is missing in a language, add it in [Words and texts](../screens/words.md).
### 4 and 5. Test again and sign
**Does it improve?** compares before and after, also in the neighbouring topics. If one gets better and the other worse, go on trying. Then ask for the signature, as in [any change](change-an-answer.md).

## Where it can turn off

| What happens | What to do |
|---|---|
| The right topic opens and the reply is still wrong. | It is not this problem. Change the article. |
| Two topics are really the same. | [Join them](move-split-join.md). |
| It works in English and not in another language. | Look at the words of that language. |
| The result changes each time. | Add more phrases. Few phrases say little. |

## How it ends

Customers get to the right topic more often. **Versions** of the topic says whether it helped, with the same phrases before and after.

## Time limits

| What | How long |
|---|---|
| To sign | The description of a topic is low risk: 5<!-- = settings.due.low --> working days |

## For whoever maintains it

- The assistant sees the name, the description and the words of each topic, never the articles, until it opens one.
- `desk/finding.py` asks the same model with the same map. A result only counts for that content and that model.
- `desk/suggesting.py` finds topics that are alike without a model, by their words.
