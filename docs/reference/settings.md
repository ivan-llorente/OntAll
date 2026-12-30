---
title: Settings
summary: Every setting, the value with which it begins and what else it can be.
also: [configuration, options, defaults, values]
---
## How to read it

They are changed in [Settings](../screens/settings.md), with the signature of another person. A company can begin with other values, in its part of `knowledge/settings.yaml`.

## The list

| Setting | Its name in the code | At the start | What else it can be | What it says |
|---|---|---|---|---|
| Low risk change | `signatures.content.low` | 1 | 2, 3 | A typo, the description of a topic. |
| Medium risk change | `signatures.content.medium` | 1 | 2, 3 | The meaning of an answer, a new article. |
| High risk change | `signatures.content.high` | 1 | 2, 3 | A figure, a deadline, a requirement. |
| A country's own answer | `signatures.country` | 1 | 2, 3 | Its market reviewer signs first. |
| Policies and actions | `signatures.policy` | 1 | 2, 3 | Risk and compliance signs first. |
| What the chat does by itself | `signatures.autonomy` | 1 | 2, 3 | The owner of the action signs first. |
| Repetitions to look into a failure | `tests.repeat_failure` | 5 | 3, 10 | — |
| Repetitions before signing | `tests.repeat_check` | 3 | 1, 5 | With all the questions. |
| If a critical question gets worse | `tests.critical_blocks` | It blocks | It asks for a reason | Scams, life at risk, money and taxes. |
| Reserved questions | `tests.hide_reserved` | Hidden | In view | Those that whoever writes does not see. |
| Invented customers try a draft | `rehearsal.starts` | By themselves | Only before signing, Never | Before it can be signed. |
| Times that each invented customer asks | `rehearsal.rounds` | 3 | 1, 5 | One that fails once counts. |
| Limit of what they may cost | `rehearsal.cap` | $25 for each draft | $5 for each draft, $10 for each draft, $50 for each draft, $100 for each draft, No limit | Over it, they do not start and the author is asked. |
| Review a high risk piece after | `review.high` | 6 months | 3 months, 12 months | — |
| Review a medium risk one after | `review.medium` | 12 months | 6 months, 24 months | — |
| When a high risk one expires | `review.when_expired` | The chat stops using it | It only warns | — |
| A figure without a source raises the risk | `unsourced_figure` | If that sentence changes | Always, Never | — |
| The AI looks for what does not agree | `disagree.ai` | Yes | No | While somebody writes an article. Figures are always compared. |
| Pieces that it compares with | `disagree.candidates` | 10 | 5, 20 | The most alike, and as many of the same topic. |
| Where it looks for what does not agree | `disagree.within` | In the whole company | Only in the department of the piece | Only what is said in the same country, in any case. |
| May a country make a common policy stricter? | `policies.country_may_tighten` | Yes | No | It can never relax it. |
| Working days to sign | `due` | 1, 2 and 5 | 2, 5 and 10 | High, medium and low risk. |
| Keep what was checked in each decision | `trace.keep_values` | Yes | No | Apart from the customer's identity. |
| Days that it is kept | `trace.days` | 90 | 30, 365 | Then it is deleted. |
