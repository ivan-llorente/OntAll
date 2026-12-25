---
title: Home
summary: What the product does, how much there is in each part, and the way to every page.
also: [start, header, menu, sign out, account, role, company, permissions, vendors, install, first time]
pages: [home]
calls: [desk/overview, desk/screen, desk/companies, info]
code: ["web/app/(staff)/page.tsx", "web/app/(staff)/overview/page.tsx", web/frame/frame.tsx, web/frame/portal.tsx, web/frame/account.tsx, web/frame/screen.tsx, web/lib/server.ts, desk/overview.py, desk/api.py, desk/people.py]
tests: [tests/test_overview.py, tests/test_web.py, tests/test_people.py]
---
## In short

The home page says what OntAll is for: assistants built on your ontology and knowledge graph, with customer support as the first use. It explains it with a real published answer and shows how much there is in each part. This page also explains the header, which is the same everywhere: the company, the person and the menu.

## Who can open it

Everybody who works in the company. It shows only what customers can read and plain counts. Whoever has no permission sees neither the counts nor how to install and load the product. The links to other pages appear only if you may open them.

## What you see

### The header

- <!-- frame.brand -->**OntAll**, the name of the product, which brings you here. Its symbol is two things and the relation between them, which is what a knowledge graph is made of. On a window of medium width only the symbol is left.
- <!-- frame.menu -->The menu: **Demands**, **Test bench**, **Cases**, **Content**, **Review**, **Quality**, **Rules** and **How it works**. You see only what you may open. Without any permission, **Demands**, **Content** and **How it works**. A group with several pages shows them at the side.
- <!-- frame.company -->**Company**. It is hidden if there is only one. When you change it, you stay in the same section.
- <!-- frame.person -->Your name and what you are here. It opens a small menu, with <!-- frame.profile-link -->**Profile** and **Sign out**.
- **Help**, which opens the documentation of the screen where you are.

If this web is one of several products, [the bar of the portal](../mechanisms/portal.md) is over the header. Then the name of the product and yours are in that bar, with a box to [find anything by its name](../mechanisms/portal.md) (on a narrow screen, **Close** puts it away), the first page is [Demands](demands.md), and **Overview**, in the menu, brings you here.

<!-- frame.menu-narrow -->On a narrow screen the menu folds behind the button **Menu**. The Escape key closes it.

### One question, the answer of each country

- <!-- home.example-question -->Up to 3<!-- = desk.overview.EXAMPLES --> published questions, each of a different department. None of them is stopped now.
- <!-- home.example-country -->The same question with the answer of each country.
- <!-- home.example-changes -->When you change country, the words that are different are marked for a moment.
- <!-- home.example-steps -->Who does each step: the model, the code or a person.
- <!-- home.example-reviewed -->When a person last reviewed it. It is the published text, not a reply of the model.

### From a document to an answer

Four steps with what there is now in each one:

| Step | What it counts |
|---|---|
| Bring what you know <!-- home.step-documents --> | Documents, and those that wait for a weight. |
| Turn it into signed content <!-- home.step-content --> | Articles, topics, and drafts to sign or still open. |
| Answer customers <!-- home.step-talks --> | Conversations of customers and open cases. |
| Find what fails <!-- home.step-tests --> | Tests, and how many passed the last time. |

<!-- home.step-links -->Under each step are the pages where that work is done, if you may open them.

<!-- home.rules -->**Your rules hold at every step** says how many rules and actions there are, with links to change them.

### Use the vendor you prefer

<!-- home.vendors -->Which model answers now, and what to set in the server to use another vendor. Your content, rules and tests are the same with any of them.

## What you can do

| On the screen | What happens | Who may | Can it be undone? |
|---|---|---|---|
| **Talk to it as a customer** <!-- home.try --> | Opens the [test bench](bench.md). Whoever has no permission sees **Read what is published**, which opens the [content](content.md). | Whoever has a permission | Nothing changes |
| **See how it works** <!-- home.how --> | Opens this documentation. | Everybody | Nothing changes |
| **Sign out** <!-- frame.sign-out --> | You are out of all the products of the portal in this browser. It asks nothing. [Sign in and out](../mechanisms/sign-in.md) says how. | Everybody | Sign in again |
| A question or a country | Shows that published answer. It calls no model. | Everybody | Nothing changes |
| A vendor, and **Copy** | Copies the line to run where the server is. | Everybody | Nothing changes |
| **Try it with your own documents** <!-- home.bring --> | Gives the command that reads your folder. Running it calls the model and costs money. | Whoever has a permission sees it. It is run in a terminal | Everything stays in drafts until somebody signs |

## States and messages

| What you read | What to do |
|---|---|
| **Nothing is loaded yet** <!-- home.nothing-loaded --> | Run one of the two commands of the page and press **Look again**. |
| **Customers get no answers yet** <!-- home.no-answers --> | Nothing is published. Sign what is in drafts, or write the first article. |
| “Pick one, set it in the terminal of the server and start it again” <!-- home.no-key --> | There is no key of a model, so nobody can chat. The other pages already work. |
| “You do not have permission to see this.” <!-- frame.not-allowed --> | Ask the person whom the page names: they administer access. If it names nobody, nobody else gives access yet. |
| “Your access is not active” <!-- frame.inactive --> | The person is suspended. Somebody has to give the access back. |
| **Nothing here called…** <!-- frame.nothing-called --> | The link is wrong, or what it names is gone. It is not a permission that you lack. Check the link, or look for it in the page that it offers. |
| **There is no such company**, **Nothing is loaded** <!-- frame.no-company --> | Choose another company in the header, or load one. |
| **There is no such page** <!-- frame.no-page --> | The address is wrong. Check the link, or pick a page in the header. |
| “The server does not answer” <!-- frame.server-down --> | The program in Python is not running. Start it with `uv run python server.py` and press **Try again**. |
| “See how it is now” <!-- frame.changed --> | Somebody changed the same thing before you. Look at it again before you decide. |

## What happens next

From here the usual way is the [test bench](bench.md) to see an answer, and the [inbox](inbox.md) to see what waits for you.

## Common questions

### Can I send somebody the address of a page?

Yes. They sign in, and get to that page. <!-- frame.address -->The address carries the company and the filters. <!-- frame.back -->Going back leaves you where you were on the page. <!-- frame.old-addresses -->The addresses of earlier versions lead to the new ones.

### Why can nobody else on the network open it?

<!-- frame.local-only -->The two programs answer only on the computer where they run. To put the web somewhere else, set `WEB_URL`, with a real sign-on. The program in Python always stays behind the web.

## For whoever maintains it

- `web/frame/frame.tsx` paints the header and the side, and knows the company and who has signed in. `web/frame/screen.tsx` asks whether the page may be opened and shows it. [Add a page](../guides/page.md) says how one is made.
- `web/lib/server.ts` is the only place from which the web calls the program in Python. It adds who has signed in, and refuses what was not asked for with an address of this computer or of `WEB_URL`.
- `web/frame/account.tsx` paints the menu of the name. Signing out leaves the page whole, so that nothing of it stays in the browser.
- `MENU` and `INSIDE` in `desk/api.py` say which pages there are, and which permission each one needs.
- <!-- frame.size -->`server.py` refuses a request of more than 20 MB.
- <!-- frame.announce -->What changes without a new page is also said to screen readers, through `desk.say`. <!-- frame.skip -->The first link of each page jumps to the content.
- `COUNTS` in `desk/overview.py` has every count of the page. An answer longer than 180<!-- = desk.overview.SHORT --> characters is not an example.
- The address is `/` when this web is alone, and `/overview` in both cases. In a portal, `/` goes to `/demands`.
- The vendors of `web/app/(staff)/overview/page.tsx` follow those of `assistant/providers.py`. A test compares them.
