---
title: Add a kind of piece
summary: What to change so that the content can say something that no kind of piece says well.
also: [new type, model.yaml, schema, ontology, card type, field]
---
## In short

Think first whether a field is enough. If not, a new kind begins in `knowledge/model.yaml`, and then you have to say how the assistant reaches it, who sees it and how it is edited. It changes the program, so it needs its tests.

## When to use it

Almost never. The ones that there are do for a bank and for a shop. Look at [Kinds of piece](../reference/kinds.md) and ask yourself:

- Is it something that is said? Perhaps it is an article, a product or a service.
- Is it a rule that code checks? It is a policy.
- Is it a datum of one that exists? Add a field, which is the first step below and no more.

## Steps

1. Add it to `types` in `knowledge/model.yaml`, with its layer, its fields and which ones are optional. If customers must not read it, put it in `internal` too.
2. Give its plural in `PLURAL`, in `knowledge/check.py`. With that it is in the lists and in the search of **Content**.
3. If its fields need a check of their own, write it in `check_cards`, in the same file.
4. Say when the assistant gets it: `topic`, in `assistant/knowledge.py`, brings the pieces that go with a topic.
5. If somebody has to be able to stop it, add it to `PIECES` and `HELD` in `assistant/stops.py`, with its prepared text.
6. If the AI can write it, say which field is its text: `MAIN`, in `desk/proposing.py` and `desk/extracting.py`.
7. Say who signs it and how risky it is to change it: `desk/signing.py` and `desk/risk.py`.
8. Write a piece of the new kind in an invented company, and load it.
9. Say what it is in `docs/reference/words.yaml`, explain it in [Pieces and their links](../mechanisms/cards.md), and run `uv run python docs.py --write`.

## How to know that it worked

- `load.py` loads the piece, and refuses it if a field is missing.
- It is in **Content**, and it opens in a draft.
- In the test bench, the assistant opens its topic and gets it.
- There are tests for each step. [Document a change](document-a-change.md) says what is still without its page.

## How to go back

Take its pieces out of the content first and publish. Only then take it out of the model. Earlier releases go on having it, so do not reuse its name for something else.
