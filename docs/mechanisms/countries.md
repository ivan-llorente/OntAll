---
title: Countries
summary: How each customer gets the answer of their country, and why the language does not decide it.
also: [market, locale, variant, localisation, region, by market]
code: [assistant/variants.py, knowledge/check.py]
tests: [tests/test_variants.py, tests/test_poc.py]
---
## In short

The country decides **what** is answered. The language only decides **how** it is said. The country comes from the contract of the customer. Each piece has a common text, and a country may replace a part of it. Code puts them together before the model reads anything.

## The problem it solves

The same question may have another answer in another country, and all of them look alike. If the model had to choose, one day it would give a customer of Portugal the deadline of Spain.

## How it works

| A piece can say | What it does |
|---|---|
| In which countries it exists | In the others, nobody gets it |
| What changes in one country | That part replaces the common one |
| That each country needs its own answer | Without one, it cannot be published there |

The model gets only the text of that country. It does not know that there are others.
### Somebody who has not signed in
There is no contract to look at. If the answer is the same everywhere, it is given. If not, code asks in which country. It never guesses it from the language.
### When the common text changes
The countries with their own text go on as they were, and somebody of each one [has to decide](../processes/a-country-says-it-differently.md).

A country may make a rule stricter, but not less strict.

## An example

A customer with a contract in Germany writes in Spanish from Lisbon. They get the answer of Germany, in Spanish.

## What it does not do

- It does not find out where the customer is.
- It does not translate a text to make the one of a country. The knowledge is in one language, and the model answers in that of the customer.

## Where you see it

- In [Content](../screens/content.md), you choose the country to read.
- In [Countries](../screens/markets.md), you see what waits for a decision.

## For whoever maintains it

- The fields are `markets`, `by_market` and `needs_market_answer`, in `model.yaml`.
- `card` has a row for each country, already put together. That is why it is not worked out in each message.
- `assistant/variants.py` notes what each country has to look at, in the same transaction that publishes.
