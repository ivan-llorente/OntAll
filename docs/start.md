---
title: How it works
summary: What OntAll is, how its parts fit together and where to begin reading.
also: [documentation, help, overview, introduction, manual]
code: [desk/api.py]
---
## In short

OntAll makes assistants built on the ontology and knowledge graph of a company. The company puts in what it knows. People sign it. An assistant then answers with it, and does things. Customer support is the first use, and the one explained here.

Three ideas explain almost everything:

- **The model talks, code decides.** The model understands and writes. Whether an action may run is checked by code, and the model cannot skip it.
- **Nothing reaches customers without a person.** The AI may propose a text. Somebody of the company signs it, and never the person who wrote it.
- **Every country has its own answer.** A customer gets the text of their country, in their language.

## The whole circle

1. A document comes in, and the AI turns it into small pieces: answers, rules, actions.
2. Somebody reviews each piece and signs it. It is published.
3. A customer asks. The chat opens the right topic and answers with its pieces.
4. If they ask for something to be done, [the gate](mechanisms/gate.md) checks the rules first.
5. What the chat cannot solve goes to a person, in [Cases](screens/cases.md).
6. What went wrong becomes a proposal, and [changes what customers read](processes/change-an-answer.md).

## Where to begin

| If you | Begin with | And then |
|---|---|---|
| Have just arrived | [Content](screens/content.md): you can read all that is published, without asking | [Permissions](mechanisms/permissions.md), for when you need to do something |
| Build something in the company | [Demands](screens/demands.md): what the company asks of your work | [Permissions](mechanisms/permissions.md) |
| Answer customers | [Cases](screens/cases.md) | [The gate](mechanisms/gate.md), to know why something is blocked |
| Write or sign content | [Change what customers read](processes/change-an-answer.md) | [Inbox](screens/inbox.md) |
| Look after the product | [Change what customers read](processes/change-an-answer.md) | [The gate](mechanisms/gate.md) |
| Maintain the program | [The gate](mechanisms/gate.md) | [Document a change](guides/document-a-change.md) |

New words are in the [glossary](glossary.md).

## How this documentation is made

There are five kinds of page:

- **Screens** say what a page of the web is for and everything that can be done in it.
- **Processes** follow one task from beginning to end, through several screens.
- **Mechanisms** explain how the system decides, and why.
- **Guides** are steps for whoever installs, runs or changes the program.
- **Reference** is the lists of everything that there is.

Each page begins with the shortest answer. The details for whoever maintains the program are always at the end.

Pages marked **To write** are not finished. They already list what they will explain. The company of the examples is invented.
