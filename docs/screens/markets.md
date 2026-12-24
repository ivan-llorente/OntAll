---
title: Countries
summary: What each country says of its own, and what to decide there when the original changes.
also: [market, variant, local, override, translation, original, stricter]
pages: [markets]
calls: [desk/market_list, desk/market_get, desk/market_keep, desk/market_save, desk/market_combine]
permissions: [market]
tables: [variant_review]
code: ["web/app/(staff)/markets/[[...piece]]/page.tsx", "web/app/(staff)/markets/[[...piece]]/decide.tsx", "web/app/(staff)/markets/[[...piece]]/shared.ts", desk/variants.py, assistant/variants.py]
tests: [tests/test_variants.py]
---
## In short

A piece has an original text that serves for all, and a country can have its own. When the original changes, the text of the country does not change by itself. This page shows what is waiting for a decision in each country and lets you decide.

## Who can open it

Everybody with a permission in the company can read it. Whoever reviews the country decides. If the company has nobody for the countries, the owner of each piece decides.

## What you see

### The list of a country

- <!-- markets.country -->**Country**, to choose it.
- <!-- markets.originals -->**Originals that have changed**: what changed, what the country says, since when, and its state.
- <!-- markets.going -->**Originals that are going to change**: they wait for a signature. You can prepare yours now and publish both at once.
- <!-- markets.own -->What the country says of its own.
- <!-- markets.missing -->What does not exist there.
- <!-- markets.rules -->**Rules**, with a mark on those that are different there.

### One piece in one country

- <!-- market-piece.three -->**Three texts**: the original before, the original now and the text of the country. What is different is marked.
- <!-- market-piece.numbers -->For a rule, its numbers. The page says who will sign: a stricter number needs one signature, and a wider one goes to other people.
- <!-- market-piece.all -->**Every country**: what each one has of that piece.

## What you can do

| On the screen | What happens | Who may | Can it be undone? |
|---|---|---|---|
| “Combine” <!-- market-piece.combine --> | The model puts the figures of the country in the new wording. It costs money, and the button says about how much. You read it before it is saved. | Whoever decides there | Yes, nothing is saved yet |
| “Keep” the text of the country <!-- market-piece.keep --> | Says that it is right as it is. Nothing changes for customers. | Whoever decides there | You can still change the text |
| **Adopt the original** <!-- market-piece.adopt --> | Puts in a draft that the country says the same as the rest. | Whoever decides there | Yes, discard the draft |
| **Do not offer it here** <!-- market-piece.not-here --> | Puts in a draft that the piece stops existing there. It is high risk, and you see what a customer who asks will hear. | Whoever decides there | Yes, discard the draft |
| Write the text and its source <!-- market-piece.write -->, then **Save as a draft** or **Save the changes** | Keeps your text in a draft. Customers notice nothing until it is signed. | Whoever decides there | Yes, discard the draft |
| **Leave it** | Closes the question of **Adopt the original** or **Do not offer it here** without doing it. | Whoever decides there | Nothing changes |
| **Add a requirement** <!-- market-piece.requirement --> | Opens the rule, for that country. | Everybody can read it | Nothing changes |

<!-- market-piece.test-sign -->Once there is a draft, you test it and ask for its signature on this same page.

## States and messages

| What you read | What it means |
|---|---|
| **Pending** | The original changed and nobody has decided here. |
| **Decided** | Somebody combined, kept or adopted it. The row says who. |
| **Not applicable** | The original is again as it was, or the piece was removed. |
| “Only the wording changes” | No figure or condition is different, so it is less urgent. |
| “Here each country needs its own text, so the original cannot be adopted.” | The piece has no common answer. |
| “Only whoever reviews … decides” | You can read it, but the decision is of the people named. |

## What happens next

Until you decide, customers of the country go on getting the text of the country. After 10<!-- = desk.variants.PATIENCE --> working days without a decision, the owner of the piece is told.

## Common questions

### Which country does a customer get?

The one of their contract. Somebody who writes in German with a Spanish contract gets the answer of Spain.

### Why is my text not changed together with the original?

Because the country has its own for a reason, such as another price or another law. Only a person knows whether that reason still holds.

## For whoever maintains it

- A country keeps in its card only the fields that are different, under `markets`.
- `variant_review` has what waits for a decision. A release writes it when an original changes.
- `risk.stricter` says whether a rule is stricter. If the program cannot tell, it counts as wider.
