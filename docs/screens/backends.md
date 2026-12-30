---
title: Backend services
summary: The cards that come out of what a service publishes of itself, which product sees each one, and what a new version touches.
also: [sdlc, artifacts, glossary, ubiquitous language, domain model, openapi, prd, adr, contract, drift, boundaries, microservice]
pages: [backends]
calls: [desk/backends_list, desk/backends_get, desk/backends_save, desk/backends_sign, desk/backends_arrive]
tables: [backend_version]
code: ["web/app/(staff)/backends/page.tsx", desk/backends.py]
tests: [tests/test_backends.py, tests/test_noticing.py, tests/test_backends_of_the_bank.py]
---
## In short

A service publishes its words, its domain, its API and its decisions. This page shows the cards that come out of them, asks what the service does not know and opens each card to a product. Nothing counts until somebody signs it. It is a simulation, with invented services. Both products have it in **Knowledge**.

## Who can open it

Whoever may read the content. What each one can do in it depends on their permissions.

## What you see

- <!-- backends.versions -->The version that the service runs, and the one whose cards count. They can be different.
- <!-- backends.changes -->**What this version touches**: each change since the version that was signed, what it means and which cards it touches.
- <!-- backends.cards -->**What comes out of its artifacts**: each card, the files that it comes from and the products that may see it.
- <!-- backends.questions -->**What the service does not know**: who decides, when the customer proves who they are, who signs and what is done if something is missing.
- <!-- backends.sees -->**What each product sees**: all that OntAll Assistant would get, the steps of OntAll Flows, or all that the team wrote.
- <!-- backends.back -->**What goes back** to the team of the service: what the work of operations has found that nobody has written.

## What you can do

| On the screen | What happens | Who may | Can it be undone? |
|---|---|---|---|
| The boxes of a card, or **Open as suggested** <!-- backends.open --> | Opens or closes the card to a product. | Human agents of the department, whoever may propose in it, and whoever looks at its new versions | Yes, until it is signed |
| An answer to a question, and **Save the figure** if it has one <!-- backends.answer --> | Adds the step or the condition that depends on it. | The same | Yes, until it is signed |
| **Sign these cards** <!-- backends.sign --> | Its flow can be started in OntAll Flows. The cards of the version before stop counting. | Whoever is responsible for the department, if they have not prepared it | Not here |
| **Simulate the next version** <!-- backends.arrive --> | The service runs its next version. The cards that count do not change. | Any of them | No |

Customers notice nothing. What is open to OntAll Assistant is only shown on this page.

## States and messages

| What you read | What it means |
|---|---|
| **Waits for a signature** | Its cards do not count yet. |
| **Signed: its cards count** | OntAll Flows uses them. |
| **Breaks a step** | The service no longer has something that a step uses. A case that gets there stops. |
| **No longer agrees** | A card says something that is not so in the service. |
| **Asks something new** | People have to answer a question that did not exist. |
| **Touches no card** | Nobody has to do anything. |
| “which is a technical word of the service” | An answer for customers has a word that only the team understands. |

## What happens next

Until somebody signs a version, it is in the [inbox](inbox.md) of whoever looks at it: the head of the department, if no review says otherwise. The flow is in [Flow cases](flows.md), and its steps are in [Processes](processes.md).

## Common questions

### Why can I not sign it?

You have answered or opened something in it, you are not responsible for the department, or something of the list is missing.

## For whoever maintains it

- `_view` in `desk/backends.py` puts the page together. `_assistant` uses the same code that writes the rows of the assistants when something is published.
- How the cards are made is in [How a service feeds OntAll](../mechanisms/backends.md).
