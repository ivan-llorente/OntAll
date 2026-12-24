---
title: Document a change
summary: What to write when a screen, a feature or a rule changes, and how to check that nothing is missing.
also: [definition of done, contribute, docs, pull request, write documentation, screenshots, readme]
code: [docs.py, reference.py, pictures.py, web/lib/markdown.ts, web/lib/docs.ts, .github/workflows/tests.yml, .github/pull_request_template.md]
tests: [tests/test_docs.py, tests/test_pictures.py]
commands: [docs.py, docs.py --affected, docs.py --write, pictures.py, pictures.py --browser]
variables: [PULL_REQUEST]
---
## In short

A change is finished when its documentation is. It goes in the same pull request. A test fails if something new has no page, and says which page to write.

## When to use it

Whenever you add, change or remove something that a person can see, do or set: a page, a button, a rule, a setting, a call, a table, a command.

If the change alters nothing that a page explains, write in the pull request a line such as `Docs: no change, because only the names of variables change`.

## Steps

1. Ask which pages are about the code that you have changed: `uv run python docs.py --affected main`.
2. Read those pages again, and correct what is not true any more.
3. If you add a screen, copy the headings of another one, such as [Inbox](../screens/inbox.md). Each kind of page has its own headings, always in the same order.
4. Say in the header of the page what it covers: `pages`, `calls`, `settings`, `permissions`, `tables`, `kinds`, `commands`, `variables` or `jobs`.
5. Add a new page to `docs/contents.yaml`.
6. Write again what is made by itself: `uv run python docs.py --write`.
7. Check it: `uv run python docs.py`.

### What is made by itself

Nobody writes `docs/README.md`, nor what comes after **The list** in the pages of the reference. They come from the pages and from the code. The first paragraph of `docs/README.md` is in `docs.py`.

- What a list says of something is its comment in the code, so a good comment is enough.
- If it has no place for a comment, write a sentence in `docs/reference/words.yaml`.
- If something has neither, the test fails and says which.

### The pictures of the README

The first page of the repository shows some screens. If one of them looks different after your change, take its picture again:

```bash
(cd web && npm install)                                  # only the first time
uv run --with playwright playwright install chromium     # only the first time
uv run --with playwright python pictures.py              # all of them
uv run --with playwright python pictures.py chat case    # only these two
```

- It needs the database and Node, and no key. It builds the web of `web/` first, as it is now. A stand-in says what the model would say, which is written in `pictures.py`.
- It works in a database of its own and deletes it at the end. Your data are neither touched nor shown.
- With `--browser` and a path, it uses a Chromium that you already have.
- Each picture is a function of `pictures.py`, with the name of its file in `docs/pictures`. To add one, write its function, put it in `SCENES` and show it in `README.md`.
- Look at each picture before you send it. The README also says that the bank is invented and that the replies were written for the picture: keep it so.

### The logo

It is in four files, and a test checks that the drawing is the same in all of them:

- `docs/logo/logo.svg` and `docs/logo/logo-on-dark.svg`, with the name, for a light and a dark ground. The README shows them. The letters are drawn, so no font is needed.
- `web/app/icon.svg`, the icon of the browser tab.
- `.brand::before` in `web/style.css`, the symbol in the header.

If you change it, change the four, run `uv run python explain.py` and take the pictures of the README again.

### How to write

- Begin with the shortest answer. In short has 60 words at most.
- One idea in each sentence, and about 20 words at most.
- Buttons and names of the screen in bold, exactly as they are on it. Those of the customer's chat are in `languages.yaml`: write the English ones.
- For each action, say who may do it, whether customers notice and whether it can be undone.
- Names of the code only in the last section.
- Use the words of the [glossary](../glossary.md).

### Marks that nobody sees

- `<!-- inbox.next -->` says that the feature is explained there. It can be linked to.
- `30<!-- = desk.inbox.KEPT -->` ties a figure to the code. If the code changes, the test fails. For a setting, `<!-- = settings.due.high -->`.

### What the web can show

Headings of two levels, paragraphs, lists of one level, tables, quotes, blocks of code, bold, `code`, links and pictures. Nothing else, and no HTML.

## How to know that it worked

`uv run python docs.py` says that the documentation is up to date with what can be checked. The tests of the pull request say the same.

It cannot check whether a sentence is true. For that, whoever reviews the change reads the page beside it.

## How to go back

The documentation is in the same commit as the change, so undoing the commit undoes both.

What had no documentation when it began is in `docs/pending.yaml`. That list only gets shorter: what is new never goes in it.
