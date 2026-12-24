---
title: Add a page
summary: How to add a screen to the web, with its place in the menu, its permissions, its call and its documentation.
also: [new screen, frontend, route, menu, module, web, api]
code: [web/index.html, desk/api.py]
tests: [tests/test_web.py]
---
## In short

A page is a module of plain JavaScript with a function `show`. You say its name and who may open it in one list of the server, and with that it has its address, its place in the menu and its frame.

## When to use it

When people have something to do that does not fit in a page that there is. Look at the pages of its group first: a part of one of them is easier to find than one more in the menu.

## Steps

1. Add it to `SECTIONS`, in `desk/api.py`: its address, its name and the verbs that open it. `None` is for everybody.
2. Put it in its group in `MENU`, and in `READY`. If it is reached only from another page, it goes in `INSIDE`, with that page.
3. Write `web/NAME.js`, with the name of the address. It exports `show(box, desk, ...rest)`. `rest` is what comes after in the address. The tab of the browser takes its title from the `h1` of the page. Only the home page has the name of the product there, OntAll, which is also in `web/index.html`.
4. Use what there is already: `desk.call` for the server, `desk.make` for each element, `web/parts.js` for buttons and links, and the classes of `web/style.css`. Do not write HTML in a text, because a customer could have written it.
5. Write its calls in a file of `desk/`, in a `CALLS`, and add it to the one of `desk/api.py`. Each call checks its permission. That the page hides a button is not enough.
6. Whatever changes something writes it in the record, with `people.note`.
7. Write the tests: who may, who may not, and what happens if somebody else has changed it meanwhile.
8. Look at it wide, narrow, light and dark, and use it only with the keyboard.
9. Write its page in `docs/screens/`, with all that can be done in it. [Document a change](document-a-change.md) says how.

After changing `web/style.css`, run `uv run python explain.py`, because the tour has a copy.

## How to know that it worked

- It is in the menu of whoever may open it, and nobody else sees it.
- Somebody without permission who writes its address reads that they have none.
- **Help**, in the header, opens its documentation.
- `uv run python docs.py` finds nothing.

## How to go back

Take it out of `SECTIONS`, `MENU` and `READY`. If its address has been shared, send it to another page, in `web/frame.js`.
