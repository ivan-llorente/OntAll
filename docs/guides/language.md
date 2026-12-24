---
title: Add a language
summary: What to translate so that customers can write and read in another language, and who reviews it.
also: [translation, locale, new language, i18n, nine languages]
---
## In short

The content is not translated: it is written once, in English, and the model answers in the customer's language. What you translate are the words of customers and the fixed texts, which the model never writes. Somebody who speaks it reviews them before they are trusted.

## When to use it

When customers of a country write in a language that is not in the list. If the country is new too, begin with [Add a country](country.md).

## Steps

1. In `languages.yaml` of the company, add it to `languages`.
2. Translate each entry of that file: the words of each concept, the teams, the countries, the approved texts, those of the page and those of the actions. Keep the blanks, such as `{new}`, as they are.
3. Put it in `company.yaml`, in `languages` of each country where customers use it. If there are people who speak it, in `human_languages` too.
4. Add its units and its numbers in `knowledge/units.yaml`, so that a test understands “fourteen days” in it.
5. Add its most usual words to `COMMON`, in `desk/reading.py`, so that the language of a document is known.
6. If its dates are written in another order, look at `assistant/complaints.py`.
7. Load it. If a text is missing, `load.py` says which one and loads nothing.
8. Write some tests in that language, and run them. They cost money.
9. Give somebody the permission **Language reviewer** for it. They go through the texts one by one: [Review the texts of a language](../processes/review-a-language.md).

## How to know that it worked

- In the customer's chat, the language is in the list, and all the fixed texts are in it.
- The tests in that language pass. Each run also checks in which language the assistant answered.
- In [Words and texts](../screens/words.md), it is there with what is still to review.

## How to go back

Take it out of `languages` of each country, and load again. Its translations can stay in the file. Open conversations go on as they began.
