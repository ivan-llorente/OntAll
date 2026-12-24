---
title: Add a country
summary: What a new country needs, from its hours and holidays to its own answers and its autonomy.
also: [market, new market, holidays, time zone, by_market, expansion]
---
## In short

A country begins with what is common to all. Then you write only what is different there: answers, limits, hours and holidays. No action is done by itself in it until somebody turns it on.

## When to use it

When the company begins to work in another country, or when the same country needs two different sets of answers.

What decides the answer is the country of the contract, never the language or the place from which the customer writes.

## Steps

1. In `company.yaml`, add it to `markets`: its name, the languages of customers, the languages of the staff, and the main one. If one is new, see [Add a language](language.md).
2. In `languages.yaml`, write the name of the country in each language.
3. In `knowledge/settings.yaml`, give its time zone in `time_zones`.
4. In `knowledge/holidays/`, add its public holidays to the file of each year. Without them the chat does not say when a team opens, and gives no deadline in working days.
5. Load it with `--draft`. A piece with `needs_market_answer` stops it until it has the answer of that country.
6. Read all that is common, and ask in each one: is it so there? What changes goes in `by_market`. What does not exist there is limited with `markets`.
7. In `complaint_rules`, write how long there is to answer a complaint and where the customer can go next. It has to be signed by somebody who knows the law. Until then, no answer to a complaint can be sent there.
8. Add invented customers and tests of that country.
9. Give permissions for it, at least one market reviewer: [Give, cover and suspend access](../processes/give-access.md).
10. Publish, and turn on its actions one by one: [Give more autonomy to an action](../processes/more-autonomy.md).

## How to know that it worked

- In [Countries](../screens/markets.md), it is there, with what it says of its own.
- The same question, asked by a customer from there and by another one, gets the answer of each country.
- [Autonomy](../screens/autonomy.md) shows all its actions off.

## How to go back

Turn its actions off, and publish the release that there was before. If it already has customers, do not take it out: their conversations and cases are of that country.
