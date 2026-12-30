---
title: Documents that contradict each other
summary: How a contradiction between two documents is found and what is done until somebody decides.
also: [conflict, clash, contradiction, weight, precedence]
code: [desk/clashes.py]
tests: [tests/test_clashes.py]
tables: [clash]
---
## In short

The AI points out that two passages say different things. Code decides if it is a real contradiction: the same subject, the same countries and another value. Until a person says which one is right, there is a gap in every piece that says it, and it cannot be signed.

## The problem it solves

Every company has two documents that do not say the same. If the system chose one without saying it, nobody would know until a customer complained.

## How it works

| It is a contradiction | It is not |
|---|---|
| “14 days” and “30 days” for the same thing | “14 days” in general and “30 days in Germany” |
| A document and what is published do not agree | The same document has a new version |
| Two documents with the same weight | A ticket says something else: it is only noted |

The answer belongs to the question, not to a piece. So it is written at once in all the pieces that say it. It can be changed until one of them is signed.
### The weight does not decide alone
A document that rules wins over one that helps, and the page says so. But a person decides. If they choose the one that weighs less, they have to give another document that supports it, and whoever looks at contradictions is told. The content says who that is: Risk, to begin with. See [Who looks at what happens](who-looks.md).

## An example

The conditions say that a return takes 14 days. An old guide says 30. Three articles name it. The owner presses 14 days once, and the three are written.

## What it does not do

- It does not see a contradiction that the AI did not point out, unless the figure is another than the published one.
- It does not compare what a person writes with what is published. That is in [Something else is already said](disagreements.md).
- It does not say which document is out of date. Somebody has to stop using it.

## Where you see it

- In [Sources](../screens/sources.md), in the review of a topic.
- In [Two documents do not agree](../processes/documents-that-disagree.md), step by step.

## For whoever maintains it

- `found` in `desk/clashes.py` decides if it is one, and `against` compares with what is published.
- In the sentences there is a mark, `{clash 12}`, until there is an answer. `settle` writes it.
- Choosing a value does not make anybody an author, so they can still sign.
