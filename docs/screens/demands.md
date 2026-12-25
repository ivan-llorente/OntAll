---
title: Demands
summary: What the company asks of the work that its teams build, by area, with why, when it applies and who answers for it.
also: [company knowledge, legal, security, data protection, compliance, requirement, obligation, retired, area, version, not approved]
pages: [demands]
calls: [desk/demand_list, desk/demand_get]
tables: [demand, demand_area, demand_version]
code: ["web/app/(staff)/demands/page.tsx", "web/app/(staff)/demands/[demand]/page.tsx", "web/app/(staff)/demands/shared.tsx", "web/app/(staff)/page.tsx", desk/demands.py, demands/demand.py, demands/reading.py, demands/bringing.py, demands/files.py, demands/postgres.py]
tests: [tests/test_demands.py, web/e2e/web.spec.ts]
---
## In short

A demand is something that the company asks of the work that is built, such as a rule of Legal or Security. A team cannot turn it off. Here you find it, and read what it asks, why, when it applies and whom to ask. The assistant for customers never uses the demands.

## Who can open it

Everybody who works in the company, without asking. Nobody sees a draft here, and its address says that there is no such demand.

## What you see

In [a portal](../mechanisms/portal.md) this is the first page, and its title is **Company knowledge**.

### The list

- <!-- demands.search -->**Search the demands**, at the top.
- <!-- demands.areas -->The demands together by area, each one in a sentence. Under the name of the area is the person to ask.
- <!-- demands.state -->How each one stands, its version, and since when it applies.
- <!-- demands.changed -->“Changed”, with the day, if a new version came in the last 7 days.
- <!-- demands.retired -->At the end, folded, the retired ones.

### A demand

- <!-- demands.back -->**Back to** and the name of the work, if you came from it. See [Go to another product](../mechanisms/portal.md).
- <!-- demands.first -->First, if it does not apply today: that it is retired and which one replaces it, or from when it applies.
- <!-- demands.asks -->What it asks, in one sentence and then with its detail.
- <!-- demands.why -->**Why** it is asked, and **When it applies**.
- <!-- demands.checked -->**How it's checked**. No demand says it yet, and the page tells you so.
- <!-- demands.answers -->**Who answers for it**: the area, the person to ask, the state, the version and since when. No demand has its source yet.

## What you can do

| On the screen | What happens | Who may | Can it be undone? |
|---|---|---|---|
| **Search** <!-- demands.find --> | Shows the demands that have all the words, also the retired ones. The words are marked. The address keeps the search, so you can share it. | Everybody | **Clear search** |
| A demand <!-- demands.open --> | Opens it. Its address is always the same, though its title, its area or its version change, so you can send it. Whoever opens it signs in first, if they have not. | Everybody | Nothing changes |
| **Team knowledge** <!-- demands.guides --> | After a search in a portal, leads to the guides on how to do something. They are not demands. | Everybody | Nothing changes |

Nothing is decided or written here.

## States and messages

| What you read | What it means |
|---|---|
| **In force** <!-- demands.in-force --> | Somebody approved it, and it applies. |
| “Loaded, not approved by anyone” <!-- demands.loaded --> | It came from a file, as an example. It is not a decision of the company. |
| “Applies from 1 January” <!-- demands.coming --> | It is published, and its day has not come. |
| “Retired since 14 October” <!-- demands.gone --> | It no longer applies. |
| “These were loaded to try things out. Nobody has approved them.” | None of the demands in the list has been approved. |
| “No demands yet.” <!-- demands.none --> | Nobody has loaded any for this company. It does not mean that the work meets everything. |
| “No demands match” your words | Try another word, or clear the search. |
| **Nothing here called…** and “There is no such demand.” | The address is wrong, or it is only a draft. Check the link, or look for it in the list. |

## What happens next

Read the demand before you begin the work. If something is not clear, ask the person that the page names.

## Common questions

### Are these the real demands of a company?

No. They are invented, as the bank is, because this repository is public. Never write a real one in it.

### What is the difference with a policy?

A [policy](policies.md) says what the assistant may do for a customer, and code checks it. A demand is for the people and the programs that build, and today it is only read.

## For whoever maintains it

- The demands of a company are in `demands.yaml`, in its folder of `knowledge/`. `uv run python load.py` brings them. Its first lines say what each field is.
- A text that changes in the file becomes another version, and the one before stays. A demand taken out of the file stays loaded, so retire it instead. If something is wrong in the file, nothing of it comes in.
- <!-- demands.approved -->A file cannot say that somebody has approved a demand, nor change one that has been approved. There is no page to approve them yet.
- The rules are in `demands/demand.py`, which knows neither the database nor the web. `demands/reading.py` finds and reads, and says what it needs from outside. `demands/postgres.py` and `demands/files.py` give it. `desk/demands.py` is the door for the web.
- `RECENT` in `demands/demand.py` is for how long a change is said: 7<!-- = demands.demand.RECENT --> days.
- The search uses the English dictionary of the database, so a word finds its plural.
- Looking for a demand by its name from [the bar of the portal](../mechanisms/portal.md) is another search: only its title and its id count, and each word may be the beginning of a longer one. It does not use the dictionary.
