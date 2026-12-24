---
title: Topic map
summary: Every topic side by side, to find those that overlap, contradict each other or that nobody has tested.
also: [overlap, duplicate, contradiction, compare, twins, linked articles, coverage]
pages: [topics]
calls: [desk/topic_map, desk/topic_pair, desk/twin_add, desk/twin_remove]
tables: [twin]
code: ["web/app/(staff)/topics/page.tsx", "web/app/(staff)/topics/compare/page.tsx", web/parts/suggested.tsx, desk/suggestions.py, desk/suggesting.py]
tests: [tests/test_suggestions.py]
---
## In short

The assistant chooses a topic by its name, its description and its concepts. If two topics look alike, it may open the wrong one. This map puts them all together with what to look at, and lets you compare two articles face to face.

## Who can open it

Everybody with a permission in the company. Only whoever may propose changes sees the buttons to act.

## What you see

### The map

- <!-- topics.metrics -->How many topics there are, and how many have no test question.
- <!-- topics.filter -->**Department**, to see its topics. <!-- topics.pages -->If there are many, they come page by page.
- <!-- topics.table -->A row for each topic: what the assistant reads of it, its articles, its test questions and phrases, and what to look at.

“What to look at” may say:

- **The description falls short**: customers' words of its articles are not in the description.
- **Overlaps with** another topic: their descriptions are alike.
- **Fact repeated in** another topic: two articles say the same.
- **Contradicts something in** another topic: two articles give different figures for the same thing.
- **Not tested**: nobody knows whether it is found. It does not mean that it is wrong.

### Two articles, face to face

- <!-- topics-compare.descriptions -->Both descriptions, side by side, if they are of different topics.
- <!-- topics-compare.confusion -->How many times the tests opened one instead of the other.
- <!-- topics-compare.answers -->Both answers, country by country. Different figures are marked.
- <!-- topics-compare.lose -->Which countries would lose their answer if the two were joined without care.

## What you can do

| On the screen | What happens | Who may | Can it be undone? |
|---|---|---|---|
| **Add a topic** <!-- topics.add --> | Opens a draft for a new topic. | Whoever may write articles | Yes, discard the draft |
| **Clarify the descriptions** <!-- topics-compare.clarify --> | Opens a draft with both descriptions together. | Whoever may change one of the topics | Yes, discard the draft |
| **Join them, country by country** <!-- topics-compare.join --> | Opens a draft where you choose what each country keeps. | Whoever may change one of the articles | Yes, discard the draft |
| **Keep both and warn me if they stop matching** <!-- topics-compare.keep --> | Links them. If a change makes their figures different, whoever signs sees it. | Whoever may change one of the articles | Yes, **Stop warning** |
| **Stop warning** | They are not linked any more. | The same | Yes, link them again |
| **Not now**, **It is fine as it is** <!-- topics.aside --> | Sets a notice aside. With the second one you may write why, and you press **It is fine**. | Whoever may change the piece | Yes, **Bring it back** |
| **Bring it back** | Shows again a notice that was set aside. | The same | Yes |
| **Previous**, **Next** | Changes the page of the list. | Everybody | Nothing changes |

## States and messages

| What you read | What to do |
|---|---|
| “Being worked out” | Wait some seconds. It happens after something is published. |
| “They could not be worked out.” | Press **Try again**. If it fails again, tell whoever maintains the server. |
| “These are made from its concepts.” | Nobody has written topics. They work, but a good description helps more. |

## What happens next

If the map says that two topics overlap, test them in [How topics are found](finding.md) before you change them. The map sees that the texts are alike. Only a test says whether the assistant gets confused.

## Common questions

### Does the map use the AI?

No. Code counts and compares words, so it is free and always says which words it saw.

### Which differences does the link between two articles watch?

Amounts, rates, dates and deadlines. It does not notice other differences.

## For whoever maintains it

- `desk/suggesting.py` has a function for each rule, and `LEAST` how much each one needs.
- They are worked out once for each release, in the background, and kept in `suggestion`.
- A notice set aside comes back when the text of one of its pieces changes.
