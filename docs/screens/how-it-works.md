---
title: How it works
summary: This documentation, with its contents, a search and an interactive tour.
also: [documentation, help, search, tour, manual]
pages: [how-it-works]
code: ["web/app/(staff)/how-it-works/[[...path]]/page.tsx", "web/app/(staff)/how-it-works/[[...path]]/here.tsx", "web/app/(staff)/how-it-works/contents.tsx", "web/app/(staff)/how-it-works/tour/tour.tsx", web/lib/docs.ts, web/lib/search.ts, web/lib/markdown.ts, web/parts/markdown.tsx, how-it-works.html, explain.py]
tests: [tests/test_docs.py, tests/test_poc.py]
commands: [explain.py]
---
## In short

Here is everything about the product, for those who use it and for those who maintain it. You can go through the contents, look for a word, or come from any screen with **Help**.

## Who can open it

Everybody who works in the company, once they have [signed in](../mechanisms/sign-in.md). It needs neither a permission nor a company, so it also opens before anything is loaded.

## What you see

- <!-- how.contents -->The contents at the side, in five sections. Only the section where you are is open.
- The page. Its title is far bigger than any other, with a line below that says what the page is for. The text always begins with the shortest answer.
- <!-- how.here -->**On this page**, at the right on a wide screen: the parts of the page, with the one that you are reading marked.
- **What this page covers**, at the end: the files, calls, tables and settings that the page explains.
- **To write** marks the pages that are not finished. They list what they will explain.

### The interactive tour

It follows real messages of the invented bank, and you can touch everything:

- <!-- how.request -->Follow a request through each call to the model and each statement to the database.
- <!-- how.cards -->Look at the real pieces, at the graph that links them and at the rules.
- Change the situation of a customer, and see what the gate answers.
- <!-- how.rag -->Compare it with a vector RAG that does the same work.

The figures of the tour are a guide. They are not measurements of a real service.

## What you can do

| On the screen | What happens | Who may | Can it be undone? |
|---|---|---|---|
| **Search the documentation** | Finds pages by their title, their headings, the names of buttons and what they explain. The address keeps what you look for. | Everybody | It changes nothing |
| **Open this page** | From the documentation of a screen, goes to that screen. | Everybody. The screen itself may ask for a permission | It changes nothing |
| **The interactive tour** | Opens the tour. | Everybody | It changes nothing |
| **Help**, in the header | Opens the documentation of the screen in front of you, in another tab. What you were doing stays open. | Everybody | It changes nothing |

## States and messages

| What you read | What it means |
|---|---|
| **This page is not written yet.** | It is in the plan. You can already read what it will explain. |
| **There is no such page** | The address is wrong. Look for it in the contents. |
| **Nothing says that. Try another word.** | No page has all the words that you wrote. The documentation is in English. |

## What happens next

Nothing here changes the product or reaches customers.

## Common questions

### Can I read it without the server?

Yes. The files of `docs/` also read well on GitHub. The tour is one file that opens by itself in a browser. Its header says **OntAll: how it works**.

### Who keeps it up to date?

Whoever changes the product, in the same change. See [Document a change](../guides/document-a-change.md).

## For whoever maintains it

- `docs/contents.yaml` has the order, and `docs/pending.yaml` what lacks documentation.
- The web paints each page on its server, with the files that the program in Python gives it.
- `web/lib/markdown.ts` turns the files into pieces, and `web/parts/markdown.tsx` paints them. It understands only what they use, and never writes HTML. The steps of a list go on with their number after a block of code.
- `explain.py` fills `how-it-works.html` with what the real code does, and with a copy of `web/style.css`. Run it after changing the pieces, the rules or the style. A test compares them. The texts around them, the title and the name of the product included, are written by hand in that file.
- An earlier link such as `/how-it-works#gate` opens the tour.
