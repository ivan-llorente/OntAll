---
title: Kinds of piece
summary: The kinds of piece of the content and the fields of each one.
also: [schema, fields, model, card types, yaml]
---
## How to read it

How they are linked is in [Pieces and their links](../mechanisms/cards.md). The same is in `knowledge/model.yaml`, which is what code reads.

## The list

| Kind | What it is | Layer | Explained in |
|---|---|---|---|
| `department` | A team that looks after a part of the content. | The things and their names | [Pieces and their links](../mechanisms/cards.md) |
| `concept` | A thing with its name, its data and its states. | The things and their names | [Words and texts](../screens/words.md), [Pieces and their links](../mechanisms/cards.md) |
| `topic` | A group of articles that are opened together. | The things and their names | [The map of topics](../mechanisms/topics.md) |
| `product` | Something that is offered, with its terms. | What is said | [Pieces and their links](../mechanisms/cards.md) |
| `service` | A place or a line where people are attended. | What is said | [Pieces and their links](../mechanisms/cards.md) |
| `reason` | Why something happened, and how to say it. | What is said | [Pieces and their links](../mechanisms/cards.md) |
| `article` | The answer to a question of a customer. | What is said | [Pieces and their links](../mechanisms/cards.md) |
| `procedure` | The steps for the staff. A customer never gets it. | What is said | [Pieces and their links](../mechanisms/cards.md) |
| `policy` | A rule that code checks before an action. | The rules | [Policies](../screens/policies.md), [Policies](../mechanisms/policies.md) |
| `action` | Something that can be done for a customer. | What can be done | [The gate](../mechanisms/gate.md) |
| `escalation` | When a person has to come in. | The rules | [Signals and passing to a person](../mechanisms/signals-escalation.md) |
| `incident` | Something that happens and that somebody has to look at. | The things and their names | [Who looks at what happens](../mechanisms/who-looks.md) |
| `role` | What somebody answers for, and the incidents that they resolve. | The things and their names | [Who looks at what happens](../mechanisms/who-looks.md) |
| `review` | Who looks at an incident, in which departments and countries. | The rules | [Who looks at what happens](../mechanisms/who-looks.md) |

### Their fields

The fields in brackets can be left out.

| Kind | Fields |
|---|---|
| `department` | `name`: text, `covers`: text, `owner`: text, (`human_hours`: text), (`opening`: opening), (`roles`: refs role), (`only`: assistant) |
| `concept` | `name`: text, `definition`: text, `data`: list, (`internal_data`: list), (`states`: list), (`relations`: relations) |
| `topic` | `name`: text, `covers`: text, `concepts`: refs concept |
| `product` | `name`: text, `description`: text, `concept`: ref concept, `terms`: map |
| `service` | `name`: text, `description`: text, `channels`: list, `hours`: text, (`phone`: text), (`opening`: opening) |
| `reason` | `concept`: ref concept, `means`: text, `say`: text, (`internal`: text), `actions`: refs action |
| `article` | (`topic`: ref topic), `questions`: list, `answer`: text, `concepts`: refs concept, `reviewed`: date |
| `procedure` | `when`: text, `steps`: list, `may_offer`: refs action, `never_promise`: text |
| `policy` | `rule`: text, `checks`: conditions, `if_fails`: text, (`hands_over_to`: ref department), (`only`: assistant), (`exception`: exception) |
| `action` | `name`: text, `target`: ref concept, `parameters`: map, `conditions`: conditions, `policies`: refs policy, (`say_if_not`: text), `level`: level, `effect`: text, (`only`: assistant), (`shows`: map), (`second_signature`: signature), (`signature_minutes`: minutes) |
| `escalation` | `name`: text, (`signal`: text), (`does_not_count`: text), (`offer_when`: conditions), (`pass_when`: conditions), `hands_over_to`: ref department, (`if_closed`: ref department), (`urgent`: flag), (`say_first`: text), (`still_allows`: refs action) |
| `incident` | `name`: text, `definition`: text |
| `role` | `name`: text, `covers`: text, `resolves`: refs incident |
| `review` | `rule`: text, `incident`: ref incident, (`departments`: refs department), `reviewed_by`: refs role |

### In any kind

| Field | What it does |
|---|---|
| `markets` | Where the card exists; without it, everywhere. |
| `by_market` | Fields that change in a market; they replace the common ones, and maps are merged. |
| `needs_market_answer` | True when the common text is not enough and every market must have its own. |
| `only_customers` | True when only customers who have signed in may read it. |
| `source` | Page a real fact was taken from: a text, or a list of {where, proves, sentence}. proves is what our text says, and sentence, the words of the source. |
