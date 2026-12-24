---
title: A country says it differently
summary: How one country gets its own answer, and what happens when the common one changes.
also: [market, variant, country, local text, adapt, original]
code: [assistant/variants.py, desk/variants.py, "web/app/(staff)/markets/[[...piece]]/page.tsx", "web/app/(staff)/markets/[[...piece]]/decide.tsx"]
tests: [tests/test_variants.py]
---
## In short

The common answer counts in every country that has none of its own. When the common one changes, each country with its own text has to decide: combine both, keep its own, adopt the common one, or not offer it. Until it decides, its customers go on getting the text of the country.

## When it begins

- The law or the offer of a country is different.
- Somebody published a change of the common text, and the country has its own.

## The way

| Step | Who | Where | Do customers notice? |
|---|---|---|---|
| 1. See what changed | Whoever reviews the country | Countries, or their inbox | No |
| 2. Decide | The same person | The page of that piece in Countries | No |
| 3. Test it and ask for a signature | The same person | The same page | No |
| 4. Sign | Another person | The review | **Yes, in that country** |

## Step by step

### 1. See what changed
[Countries](../screens/markets.md) lists what waits in each country. It shows the common text before and after, and the text of the country. It also says if any figure changed, or only the wording.
### 2. Decide
| Choice | When it is right |
|---|---|
| Combine | The new wording is good, but the country has its own figures. The AI writes it, and it costs money. |
| Keep | The change does not affect the country. Nothing is published. |
| **Adopt the original** | The country is not different any more. |
| **Do not offer it here** | It does not exist in that country. You read what customers will hear. |

If it is the first time that a country is different, use **Give a country its own answer** in the draft of the piece.
### 3 and 4. Test it and sign
As in [any change](change-an-answer.md). The person who reviews that country signs first. If they wrote it, somebody else signs.

The text of a country can be published at the same time as the common one: choose “Publish with the original” before you send it.

## Where it can turn off

| What happens | What to do |
|---|---|
| Nobody reviews that country. | The owner of the piece decides. |
| A country wants a rule that is less strict. | It cannot be. A country can only make a common rule stricter, if the settings allow it. |
| The countries delay an urgent change. | Its author can press **Publish it without them**. |
| Two languages, one country. | It is not a variant. The text is one, and the assistant answers in the language of the customer. |

## How it ends

The row says **Decided**, and who decided it. If the common text goes back to what it was before anybody decides, it says **Not applicable**.

## Time limits

| What | How long |
|---|---|
| To decide | 10<!-- = desk.variants.PATIENCE --> working days. Then the owner of the piece is told, and nothing else changes |
| To sign | The same as [any change](change-an-answer.md) |

## For whoever maintains it

- `assistant/variants.py` puts together the text of a country. What the country does not say comes from the common one.
- `desk/variants.py` opens a row for each country when a common text is published, and closes it with the decision.
- The setting `policies.country_may_tighten` says whether a country may make a rule stricter.
