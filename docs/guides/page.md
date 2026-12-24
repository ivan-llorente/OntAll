---
title: Add a page
summary: How to add a screen to the web, with its place in the menu, its permissions, its call and its documentation.
also: [next, react, component, new screen, frontend, route, menu, module, web, api]
code: [desk/api.py, web/frame/screen.tsx, web/frame/frame.tsx, web/frame/earlier.tsx, web/screens/index.ts, web/lib/desk.ts, web/lib/words.ts, web/lib/server.ts, web/parts/parts.tsx, web/parts/to.tsx, web/next.config.ts, web/playwright.config.ts, web/style.css]
tests: [tests/test_web.py]
---
## In short

A page is a folder of `web/app/` with a component of React. You say its name and who may open it in one list of the program in Python, and with that it has its place in the menu and its permissions.

## When to use it

When people have something to do that does not fit in a page that there is. Look at the pages of its group first: a part of one of them is easier to find than one more in the menu.

## Steps

1. Add it to `SECTIONS`, in `desk/api.py`: its address, its name and the verbs that open it. `None` is for everybody.
2. Put it in its group in `MENU`, and in `READY`. If it is reached only from another page, it goes in `INSIDE`, with that page.
3. Write `web/app/(staff)/NAME/page.tsx`, with the name of the address. It returns `Screen`, of `web/frame/screen.tsx`: `load` brings the data and what is inside paints it. The profile is the shortest example. For a page with others inside, such as one signature of a list, give each its own folder, and `exact={false}` to `Screen`. `useRest` gives what comes after the page in the address. The tab of the browser takes its title from the `h1` of the page. Only the home page has the name of the product there, OntAll, which is also in `web/app/(staff)/layout.tsx`.
4. Use what there is already: `desk.call` for the program in Python, `desk.address` for each link, `web/parts/` for what several pages show, `web/lib/words.ts` for dates, lists and quantities, `Side` for what goes at the side, and the classes of `web/style.css`. Never use `dangerouslySetInnerHTML`, because a customer could have written the text. What sends something goes through `useAct`, of `web/parts/parts.tsx`: it stops the button from being pressed twice, says beside it what failed, and offers **See how it is now** if somebody else has changed it. `useAfter` moves the focus once the page is painted again. `useHold` keeps the keyboard where it was in a part that is painted by itself, such as a test that is running. `OpenDraft` opens the draft of a piece.
5. Write its calls in a file of `desk/`, in a `CALLS`, and add it to the one of `desk/api.py`. Each call checks its permission. That the page hides a button is not enough.
6. Whatever changes something writes it in the record, with `people.note`.
7. Write the tests: who may, who may not, and what happens if somebody else has changed it meanwhile.
8. Add it to `web/e2e/web.spec.ts`, which opens it in a browser. The pages of `web/screens/` are already there.
9. Look at it wide, narrow, light and dark, and use it only with the keyboard.
10. Write its page in `docs/screens/`, with all that can be done in it. [Document a change](document-a-change.md) says how.

### The pages that are not in React yet
The web was made of modules that create each element by hand. Those that have not passed to React are in `web/screens/`, and they work the same. Each one exports `show(box, desk, ...rest)`, and `rest` is what comes after the page in the address. `web/frame/earlier.tsx` puts it in the frame.

To pass one to React, write its folder in `web/app/(staff)/` as in step 3, take it out of `web/screens/index.ts` and delete its module.

### How it reaches the data
The browser only talks to the web. The web sends each call to the program in Python with who asks, and that program checks the permission. The web decides nothing and never reads the database.

After changing `web/style.css`, run `uv run python explain.py`, because the tour has a copy.

## How to know that it worked

- It is in the menu of whoever may open it, and nobody else sees it.
- Somebody without permission who writes its address reads that they have none.
- **Help**, in the header, opens its documentation.
- `uv run python docs.py` finds nothing.
- In `web/`, `npm run types`, `npm test` and `npm run build && npm run e2e` pass.

## How to go back

Take it out of `SECTIONS`, `MENU` and `READY`. If its address has been shared, send it to another page, in `web/next.config.ts`.
