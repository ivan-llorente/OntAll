---
title: Tests of the program
summary: What each file of tests checks, and how they are run.
also: [pytest, unit tests, ci, coverage]
---
## How to read it

They need the database, loaded, and no key: no test calls a model. These are the tests of the program. Those of the content are in [Tests](../mechanisms/evaluation.md).

```
uv run python -m pytest -q
uv run python -m pytest -q tests/test_drafts.py
```

Each test makes what it needs and leaves the rest as it was. GitHub runs all of them in each pull request.

## The list

| File | What it checks | Explained in |
|---|---|---|
| `tests/test_access.py` | Who gives permissions, who decides, deputies, suspending somebody and the review of every six months. No key. | [Access](../screens/access.md), [Give, cover and suspend access](../processes/give-access.md) |
| `tests/test_autonomy.py` | What the chat does by itself in each country: the gate, the share of the customers, shadow, the plans and going back. No key. | [Autonomy](../screens/autonomy.md), [Give more autonomy to an action](../processes/more-autonomy.md) |
| `tests/test_backends.py` | What a service publishes of itself becomes cards that somebody signs, each product only sees what was opened to it, and a new version says what it touches. It needs the database, and no key. | [Backend services](../screens/backends.md), [How a service feeds OntAll](../mechanisms/backends.md) |
| `tests/test_bringing.py` | Documents without any order, of a company that is not in the system: its ontology, its pieces and its tests. The model's replies are prepared: this does not say how well a real one does it. | [Bring a new company](../processes/bring-a-company.md), [Bringing documents without order](../mechanisms/bringing.md) |
| `tests/test_cases.py` | The case that the chat passes to a person: what is known, what can be done, what is written to the customer and how it ends. No key. | [Cases](../screens/cases.md), [Somebody reports a fault](../processes/report-a-fault.md) |
| `tests/test_clashes.py` | When two documents do not agree: what is a clash and what is not, what an answer writes, and what waits until somebody gives it. The model's replies are prepared. | [Sources](../screens/sources.md), [Two documents do not agree](../processes/documents-that-disagree.md) |
| `tests/test_complaints.py` | The complaints desk: who can review a complaint, by when, what they decide and what the customer gets. No key. | [Complaints](../screens/complaints.md), [A formal complaint](../processes/complaint.md) |
| `tests/test_confirm.py` | The card to confirm an action, and what really happened with it: read again, not known, and never done twice. No key. | [Test bench](../screens/bench.md), [The customer's chat](../screens/chat.md) |
| `tests/test_content.py` | Reading the content from the console: lists, topics, articles, other pieces and search. No key. | [Content](../screens/content.md), [Pieces and their links](../mechanisms/cards.md) |
| `tests/test_correcting.py` | Correcting a test without giving the pass away: its conditions, its examples, the saved replies that change and who has to accept it. No real model is called. | [Tests](../screens/tests.md), [Correct or write a test](../processes/correct-a-test.md) |
| `tests/test_customer.py` | The customer's page: its notice, a person at any time, the language, where a reply comes from and "Not right". No key. | [The customer's chat](../screens/chat.md), [A customer asks and gets an answer](../processes/a-question.md) |
| `tests/test_departments.py` | Departments with roles and with people: what reaches somebody because of the department they belong to, that it lets them sign nothing, and that changing it needs a yes. No key. | [Access](../screens/access.md), [Permissions](../mechanisms/permissions.md) |
| `tests/test_diagnosis.py` | In which part of the system each failure broke. The same code has to say it of any company: here, of the bank, of the shop and of a shop whose cards are changed on purpose. No model is called. | [Experiments](../screens/experiments.md), [From a failed test to its fix](../processes/failed-test-to-fix.md) |
| `tests/test_docs.py` | The documentation: that nothing of what there is lacks its page, and that what the pages say of the code is still so. It needs neither the database nor a model. | [How it works](../screens/how-it-works.md), [Document a change](../guides/document-a-change.md) |
| `tests/test_drafts.py` | Changing the content in a draft: what is saved, who may, what is told, and the release to test it. No key. | [Drafts](../screens/drafts.md), [Change what customers read](../processes/change-an-answer.md) |
| `tests/test_expiry.py` | Review dates: when they are asked for, what the chat stops using when one passes, the notices, and "Still correct". No key. | [Content](../screens/content.md), [Inbox](../screens/inbox.md) |
| `tests/test_extracting.py` | From the passages of the documents to draft pieces: what code lets the model write, what it does with the rest, and who may do what. The model's replies are prepared: this does not say how well a real one does it. | [Sources](../screens/sources.md), [From a document to a published answer](../processes/document-to-answer.md) |
| `tests/test_failing.py` | Finding where a failure broke: what the page shows, what each check changes, who gets the failure and how it is closed. No real model is called. | [Experiments](../screens/experiments.md), [From a failed test to its fix](../processes/failed-test-to-fix.md) |
| `tests/test_finding.py` | Which topic the assistant opens first: how it is measured, the phrases, the table and who may do what. No real model is called. | [How topics are found](../screens/finding.md), [Write a new article or topic](../processes/write-a-new-piece.md) |
| `tests/test_flows.py` | OntAll Flows: the order of the steps comes out of the cards, the gate decides each one, and who the customer is is asked for where the cards say. It needs the database, and no key. | [Flow cases](../screens/flows.md), [Home](../screens/home.md) |
| `tests/test_flows_of_the_bank.py` | The flow of the invented bank: a charge that the customer does not recognise. Through the pages, with the real permissions of its staff. It needs the database, and no key. | [Flow cases](../screens/flows.md), [How a flow goes on](../mechanisms/flows.md) |
| `tests/test_full_check.py` | The full check before signing: what is asked and how many times, how it is read, what it stops, and that nobody finds a reserved question. No real model is called. | [Drafts](../screens/drafts.md), [Change what customers read](../processes/change-an-answer.md) |
| `tests/test_hours.py` | When there are people in a team, and deadlines in working days. No key. | [A request reaches a person](../processes/to-a-person.md), [Cases](../mechanisms/cases.md) |
| `tests/test_inbox.py` | The inbox and the review of a proposal: the order and its reasons, whose each thing is, when it is due, what proves each sentence, and what customers report. No key. | [Inbox](../screens/inbox.md), [Review](../screens/reviews.md) |
| `tests/test_models.py` | Choosing the model of the tests, and what is kept to compare one with another. No real model is called. | [Use a real model](../guides/real-model.md) |
| `tests/test_noticing.py` | What OntAll Flows and the services of the backend tell the inbox: a case that cannot go on and a new version, for whoever the cards say, and what that lets them do. It needs the database, and no key. | [Backend services](../screens/backends.md), [Flow cases](../screens/flows.md) |
| `tests/test_organising.py` | Moving, splitting and joining articles: that no text is lost without saying so, that all of it is undone together, and that the tests go with their article. No real model is called. | [Drafts](../screens/drafts.md), [Move, split or join](../processes/move-split-join.md) |
| `tests/test_overview.py` | The home page: what it says of each company, to anybody, and that nothing leaves with it that customers do not get. No key. | [OntAll Assistant](../screens/assistant.md) |
| `tests/test_people.py` | Who uses the console and what each one may do: the seeds, the permissions, the record, the API and its pages. No key. | [Home](../screens/home.md), [Profile](../screens/profile.md) |
| `tests/test_pictures.py` | The pictures of README.md: that each one is there, can be taken again and says what it shows. And that the logo is the same everywhere. It opens no browser. | [Document a change](../guides/document-a-change.md) |
| `tests/test_poc.py` | Everything around the model, with the real Strands loop and a real PostgreSQL, but no key. Run: uv run python -m pytest -q It needs the database. Each test works in a space of its own and deletes it. | [Test bench](../screens/bench.md), [How it works](../screens/how-it-works.md) |
| `tests/test_policies.py` | The editor of policies: whether a change widens or restricts, what would have happened with it, and who says that it is what was wanted. No key. | [Policies](../screens/policies.md), [Change a policy or an action](../processes/change-a-rule.md) |
| `tests/test_proposing.py` | Asking the AI for a change in your own words: what code lets through, that nothing changes until somebody uses it, and who is its author. No real model is called. | [Drafts](../screens/drafts.md) |
| `tests/test_providers.py` | Each provider with the real class of Strands, against a server of our own that speaks as theirs. No real model is called. | [OntAll Assistant](../screens/assistant.md), [Use a real model](../guides/real-model.md) |
| `tests/test_quality.py` | What to fix today: each signal with invented events, what counts as solved, what is read by chance and what follows from it. No key. | [What to fix](../screens/quality.md), [From a problem in the conversations to its fix](../processes/problem-to-fix.md) |
| `tests/test_releases.py` | Building a release, testing it and throwing it away, while customers keep the published one. No key. | [Releases](../mechanisms/releases.md), [Publish and go back from the terminal](../guides/publish-and-go-back.md) |
| `tests/test_requests.py` | What the customer sees before a person has their request, in which language they go on, and formal complaints. No key. | [The customer's chat](../screens/chat.md), [A formal complaint](../processes/complaint.md) |
| `tests/test_results.py` | What the results of the experiments mean: outcomes, repetitions and versions of the tests. No real model is called. | [Experiments](../screens/experiments.md), [Correct or write a test](../processes/correct-a-test.md) |
| `tests/test_reviewing.py` | Who looks at each incident: what the cards say, that it was so before there were cards, and that a change of the cards moves it once it is signed. No key. | [Who looks at what happens](../mechanisms/who-looks.md) |
| `tests/test_second.py` | The second signature: what nobody may do alone on a customer's data, who may sign it, what they see before they say what proves it, and when it no longer counts. No key. | [Second signatures](../screens/signatures.md), [An action that needs two people](../processes/two-people.md) |
| `tests/test_settings.py` | The settings: their starting values, the file of each company and the changes signed in the console. No key. | [Settings](../screens/settings.md), [Change a setting](../processes/change-a-setting.md) |
| `tests/test_settings_page.py` | Changing the settings from their page: who proposes, who signs, what is refused and when it counts. No key. | [Settings](../screens/settings.md), [Change a setting](../processes/change-a-setting.md) |
| `tests/test_shift.py` | The supervisor's shift: by when each case has to be answered, who can have it, and the exceptions to a policy that somebody else authorises. No key. | [The shift](../screens/shift.md), [An exception to a rule](../processes/exception.md) |
| `tests/test_signing.py` | Risk, signatures and publishing: who signs what, what reaches customers and when, and the files against the database. No key. | [Review](../screens/reviews.md), [Change what customers read](../processes/change-an-answer.md) |
| `tests/test_sources.py` | The documents of the company: what is read of each type, customers' data, weights, dates, versions and who may do what. No key. | [Sources](../screens/sources.md), [From a document to a published answer](../processes/document-to-answer.md) |
| `tests/test_stopping.py` | Stopping a piece or an action: what the chat does from the next message on, who may stop and who may bring it back, and the ways to do it. No key. | [Content](../screens/content.md), [Stop something at once](../processes/emergency-stop.md) |
| `tests/test_suggestions.py` | What the system suggests, the map of topics and the linked articles: that code sees what is there and says why, that what people decide lasts, and that nobody waits. No model is called. | [Content](../screens/content.md), [Topic map](../screens/topics.md) |
| `tests/test_testing.py` | Testing a draft against what is published: what is asked, how it is read, what is kept and who may do what. No real model is called. | [Drafts](../screens/drafts.md), [Change what customers read](../processes/change-an-answer.md) |
| `tests/test_tracing.py` | The trace of a conversation: what the gate checked, what is kept and for how long, and who sees what. No key. | [Conversations](../screens/conversations.md), [Rebuild what happened to a customer](../processes/rebuild-a-conversation.md) |
| `tests/test_variants.py` | Countries with a text of their own when the original changes: who is told, what each one can decide, and publishing both together. No key. | [Countries](../screens/markets.md), [A country says it differently](../processes/a-country-says-it-differently.md) |
| `tests/test_versions.py` | The versions of each piece, whether they helped, and going back to one of them. No key. | [History](../screens/history.md), [Versions](../screens/versions.md) |
| `tests/test_visitors.py` | Whoever has not signed in or writes for another person: the country, the theft button, the authorisation, and the numbers that are not kept. No key. | [The customer's chat](../screens/chat.md), [A theft reported by somebody not signed in](../processes/theft.md) |
| `tests/test_web.py` | What the web asks of the program in Python, and that every page of the menu exists in it. No key. The web has tests of its own, in web/. | [Test bench](../screens/bench.md), [Home](../screens/home.md) |
| `tests/test_wording.py` | Whether a reply gives the right figure, in the nine languages. No model and no database. | [Words and fixed texts](../mechanisms/words-texts.md) |
| `tests/test_words.py` | The words of customers and the fixed texts: who changes them, who signs, what is known of each language and what reaches customers. No real model is called. | [Words and texts](../screens/words.md), [Review the texts of a language](../processes/review-a-language.md) |
