---
title: OntAll Assistant
summary: The front of the assistant, with what it does, how much there is in each part and the way to every page.
also: [front, vendors, model, own documents, first product]
pages: [assistant]
calls: [desk/overview]
code: ["web/app/(staff)/assistant/page.tsx", web/parts/begin.tsx, desk/overview.py]
tests: [tests/test_overview.py, tests/test_providers.py]
---
## In short

The front page of the first product. It makes assistants built on your ontology and knowledge graph, with customer support as the first use. It explains it with a real published answer and shows how much there is in each part.

## Who can open it

Everybody, also without having chosen a person. It shows only what customers can read and plain counts. The links to other pages appear only if the person chosen may open them.

## What you see

### One question, the answer of each country

- <!-- assistant.example-question -->Up to 3<!-- = desk.overview.EXAMPLES --> published questions, each of a different department. None of them is stopped now.
- <!-- assistant.example-country -->The same question with the answer of each country.
- <!-- assistant.example-changes -->When you change country, the words that are different are marked for a moment.
- <!-- assistant.example-steps -->Who does each step: the model, the code or a person.
- <!-- assistant.example-reviewed -->When a person last reviewed it. It is the published text, not a reply of the model.

### From a document to an answer

Four steps with what there is now in each one:

| Step | What it counts |
|---|---|
| Bring what you know <!-- assistant.step-documents --> | Documents, and those that wait for a weight. |
| Turn it into signed content <!-- assistant.step-content --> | Articles, topics, and drafts to sign or still open. |
| Answer customers <!-- assistant.step-talks --> | Conversations of customers and open cases. |
| Find what fails <!-- assistant.step-tests --> | Tests, and how many passed the last time. |

<!-- assistant.step-links -->Under each step are the pages where that work is done, if you may open them.

<!-- assistant.rules -->**Your rules hold at every step** says how many rules and actions there are, with links to change them.

### Use the vendor you prefer

<!-- assistant.vendors -->Which model answers now, and what to set in the server to use another vendor. Your content, rules and tests are the same with any of them.

## What you can do

| On the screen | What happens | Who may | Can it be undone? |
|---|---|---|---|
| **Talk to it as a customer** <!-- assistant.try --> | Opens the [test bench](bench.md). | Everybody | Nothing changes |
| **See how it works** <!-- assistant.how --> | Opens this documentation. | Everybody | Nothing changes |
| A question or a country | Shows that published answer. It calls no model. | Everybody | Nothing changes |
| A vendor, and **Copy** | Copies the line to run where the server is. | Everybody | Nothing changes |
| **Try it with your own documents** <!-- assistant.bring --> | Gives the command that reads your folder. Running it calls the model and costs money. | Everybody sees it. It is run in a terminal | Everything stays in drafts until somebody signs |

## States and messages

| What you read | What to do |
|---|---|
| **Customers get no answers yet** <!-- assistant.no-answers --> | Nothing is published. Sign what is in drafts, or write the first article. |
| **Nothing is loaded yet** | Run one of the two commands and press **Look again**, as in [Home](home.md). |
| “Pick one, set it in the terminal of the server and start it again” <!-- assistant.no-key --> | There is no key of a model, so nobody can chat. The other pages already work. |

## What happens next

The usual way is the [test bench](bench.md) to see an answer, and the [inbox](inbox.md) to see what waits for you.

## Common questions

### Where is the other product?

In the header, first on the left. Press the name of the product and choose **OntAll Flows**. [Home](home.md) explains both.

## For whoever maintains it

- `COUNTS` in `desk/overview.py` has every count of the page. An answer longer than 180<!-- = desk.overview.SHORT --> characters is not an example.
- The vendors of `web/parts/begin.tsx` follow those of `assistant/providers.py`. A test compares them.
