---
title: Sign in and out
summary: How the web knows who you are, why nobody asks you twice, and what is forgotten when you sign out.
also: [login, log in, logout, sso, single sign-on, openid connect, oidc, session, password, account, keycloak, portal]
code: [desk/sign_on.py, server.py, sign-on/realm.json, web/proxy.ts, web/lib/sign-on.ts, web/lib/session.ts, web/lib/door.ts, web/lib/server.ts, web/frame/account.tsx, "web/app/(door)/layout.tsx", "web/app/(door)/sign-in/page.tsx", "web/app/(door)/sign-in/go.tsx", "web/app/(door)/sign-in/start/route.ts", "web/app/(door)/sign-in/callback/route.ts", "web/app/(door)/sign-out/route.ts", "web/app/(door)/sign-out/next/route.ts", "web/app/(door)/sign-out/end/route.ts", "web/app/(door)/signed-out/page.tsx"]
tests: [tests/test_sign_on.py, tests/test_people.py]
variables: [SIGN_ON_ISSUER, SIGN_ON_CLIENT_ID]
---
## In short

You sign in with your company, not with OntAll. If you have already done it in another product of the portal, you go straight in. Signing out takes you out of all of them in that browser. What you may do is another question: it is in [Permissions](permissions.md).

## The problem it solves

A list of people to pick from is enough to look around, but anybody can be anybody. And three products with three passwords is three times the same work. Here only the company says who you are.

## How it works

### To come in
1. You open a page. If the web does not know you, it asks the company's sign-on, without showing you anything.
2. If the sign-on knows you, because you came in to another product, you are on your page.
3. If it does not, you see **Sign in**, with one button. It takes you to your company's page, and then back to the page that you wanted.

That works for a link that somebody sent you too, even if it leads to a part of a page. Until you are in, nobody tells you what that page is.

The first time is the same as the others: there is nothing to fill in. Whoever has no permission here reads what is published.
### In each call
The sign-on gives a signed token that says who you are. The web keeps it where the scripts of a page cannot read it, and sends it with each call. The server checks the signature, that it is for this program, and its age. It counts for 8 hours, a working day. After that the sign-on is asked again.
### To go out
**Sign out** is in the menu of your name. It asks nothing, because nothing is lost. It ends three things, in this order:

1. Your session here.
2. That of the other web of the portal, if there is one and it answers.
3. That of the company's sign-on, in this browser.

Going back in the browser shows nothing. What works by itself, in the cloud or in a terminal, goes on.

## An example

Marta is in Work and opens an address of Company knowledge. Nobody asks her anything. Later she signs out there. Whoever opens Work in that browser is asked to sign in. A page of hers left open in another tab asks to sign in too, when somebody comes back to it or within a minute; if another person has come in, it opens again as theirs.

## What it does not do

- It does not keep passwords, and it does not make accounts.
- It does not take away a session from another browser or computer. To close somebody's access at once, [suspend them](../screens/access.md).
- It does not ask customers. The [customer's chat](../screens/chat.md) is open, and its own sign-in is simulated.
- It does not give an end date to somebody from outside the company. That is not built.

## Where you see it

| What you read | What to do |
|---|---|
| “The company sign-in isn't responding.” | It is not about your permissions. Wait a few minutes and press **Try again**. |
| “Your company account can't open this portal.” | Ask whoever the page names. To try again gives the same, so there is no button. |
| “Your sign-in expired before you finished.” | It took more than 10 minutes, or the address was an old one. Press **Sign in again**: you go on to the same page. |
| **You have signed out** | You are out of the products of the portal, in this browser. |
| “Work and Team knowledge did not answer” | You may still be in them. Open them and sign out there. |
| “The company's sign-in did not answer, so it may still know you” | If others use the computer, close the browser. The next person who opens this web is asked who they are. |
| “the server does not accept it” | The web and the program in Python do not have the same sign-on. See the variables below. |

## For whoever maintains it

It is OpenID Connect, with a code and PKCE. `docker compose` starts a small one, Keycloak, with the invented staff: each one signs in with their id, such as `marta`, and the password `ontall`. `jon` has no permission at all. To use the one of your company, set these variables:

| Variable | Where | What it is |
|---|---|---|
| `SIGN_ON_ISSUER` | The two programs | The address of the sign-on. It has to be the same in both |
| `SIGN_ON_CLIENT_ID` | The two programs | How the sign-on calls OntAll. `ontall` without it |
| `SIGN_ON_CLIENT_SECRET` | The web | What proves to the sign-on that it is this web. Never in a file of the repository |
| `ASK_FOR_ACCESS` | The web | Whom to ask to be let in: the name of a person or a team, the same for everybody. Without it, “the team that runs this portal” |
| `WEB_URL` | The web | Its address, if it is not on your computer. With `https`, the cookies only travel encrypted |
| `WORK_URL` | The web | The address of the other web of the portal. Without it, this one signs out alone and does not have [the bar of the portal](portal.md) |

- The other web of the portal asks for the demands with a key of its own, and never with the token of a person: [Go to another product](portal.md).
- The sign-on has to let people come back to `/sign-in/callback`, and to `/signed-out` once they are out.
- The id that it gives to each person, `sub`, is the id in the table `person`. That is how their permissions are found.
- The other web has three addresses with the same names: `/sign-out/next`, `/sign-out/end` and `/signed-out`. Neither web takes the address of the other from what the browser says.
- `web/proxy.ts` only looks at whether there is a session. Whether it is good is said by `desk/sign_on.py`, in each call.
- If the sign-on could not forget somebody, the web does not ask it without showing anything until somebody signs in. It would let the next person in with the name of the last one.
