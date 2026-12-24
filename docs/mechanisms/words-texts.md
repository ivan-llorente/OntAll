---
title: Words and fixed texts
summary: The words with which customers name things, and the sentences that code says without the model.
also: [synonyms, translations, languages, approved texts, templates, interface]
code: [assistant/texts.py, desk/words.py]
tests: [tests/test_words.py, tests/test_wording.py]
tables: [document]
---
## In short

Two things are kept by language. The words help the assistant to understand what customers call each thing. The fixed texts are sentences that code says letter by letter, such as a confirmation or an emergency. The model never writes them. A native speaker reviews them.

## The problem it solves

There are moments when a sentence cannot be improvised: a warning of a scam, what will change in an account or what a customer accepts. And a customer does not know what the company calls its things.

## How it works

| Kind of text | Who says it | Example |
|---|---|---|
| Words of a concept | Nobody. They help to choose the topic | “bill”, “receipt”, “recibo” |
| Approved texts | Code | What to do in a theft |
| Texts of the actions | Code | “Now”, “It will be”, “Done” |
| Texts of the page | Code | The buttons of the chat |

A fixed text may have blanks, such as an amount or an hour. Code fills them in.
### How it is known that a translation is up to date
Each translation keeps a mark of the original from which it comes. If the original changes, the translation is still used, but it says that nobody has reviewed it since.

## An example

A company adds the word “Lastschrift” to a concept. From then on, a customer who uses it reaches the right topic, without changing any article.

## What it does not do

- It is not a list of all the replies. Most of them are written by the model, in the language of the customer.
- A text without a review by a native speaker is used all the same, with its mark.

## Where you see it

- In [Words and texts](../screens/words.md), you read and change them.
- In [Review the texts of a language](../processes/review-a-language.md), you see how they are reviewed.

## For whoever maintains it

- They are in `languages.yaml` of each company and, once loaded, in the table `document` of each release.
- `interface_texts`, `urgent_texts` and `action_texts` of `model.yaml` say which ones are needed. Without one, the content cannot be loaded.
- `assistant/texts.py` gives each one an address, such as `words.account.ca`.
