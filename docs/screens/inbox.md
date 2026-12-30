---
title: Inbox
summary: Everything that waits for you, with the most pressing first.
also: [approve, sign, signature, pending, review, overdue, tray, notifications]
pages: [inbox]
calls: [desk/inbox_list, desk/inbox_draft, desk/inbox_nothing]
settings: [due]
tables: [fault_decision, clash_seen, proof_lost]
code: ["web/app/(staff)/inbox/page.tsx", "web/app/(staff)/inbox/look.tsx", "web/app/(staff)/inbox/expiring.tsx", web/parts/clash.tsx, web/parts/dates.tsx, desk/inbox.py]
tests: [tests/test_inbox.py, tests/test_noticing.py, tests/test_expiry.py]
---
## In short

The inbox is where you begin the day if you sign or propose content. It shows what waits for your signature, what became of what you sent, and what you should look at. Nothing is approved from the list: you open each proposal and decide there.

## Who can open it

- Whoever signs something: the owner of a department, whoever reviews a country, Risk, whoever signs actions, a language reviewer, or whoever is on call.
- Whoever proposes changes, stops things or gives permissions.
- Human agents, because the cases that cannot go on arrive here.
- Whoever has a role from their department.
- Whoever maintains the assistant, because failed tests arrive here.
- Whoever is responsible for other people, because they decide on their permissions.

The list also needs the permission to read content.

## What you see

At the top, how many proposals wait for you and how many are of each risk. <!-- inbox.away -->If somebody signs for you while you are away, it says who.

<!-- inbox.tabs -->Below there are five tabs, each with its count:

| Tab | What is in it |
|---|---|
| **For me** | Proposals that you can sign now. |
| **Sent by me** | Your proposals that still wait for somebody. |
| **Sent back** | Yours that came back or were rejected. Rejected ones stay for 30<!-- = desk.inbox.KEPT --> days. |
| **Expiring soon** | Pieces of yours to review in the next 30<!-- = desk.expiry.SOON --> days. |
| **To look at** | Things that are yours to know, or that somebody says are wrong. |

### The proposals

<!-- inbox.table -->Each row says the change, its risk, why it is so high in the list, who can sign it and when it is due. **Nobody can now** means that no person has the permission to sign it. **The same text was rejected before** warns you that somebody already said no.

The order is always the same: overdue first, then the highest risk, then the nearest date. After that, what more tests ask about, and what has waited longest.

<!-- inbox.others -->Not only content waits here. Changes of settings, plans of autonomy and requests about something stopped are rows too. The first two count as high risk. A request about something stopped is due the same day.

### What is in To look at

| Mark | What happened | What you do |
|---|---|---|
| **Permission** or **Review** <!-- inbox.look-access --> | Somebody asked for a permission, or permissions wait for their review. | Decide in Access. What nobody answers in 10 working days is suspended. |
| A review date <!-- inbox.look-expiry --> | A piece has expired, or is about to. | Review it, or press **I have seen it**. |
| **Seen in conversations** <!-- inbox.look-signal --> | Somebody gave you a problem of What to fix. | Open it, or go on with its draft. |
| **The original has changed** <!-- inbox.look-original --> | Your country has its own text, and the common one changed. | Decide what your country adopts. |
| **Failure of a test** <!-- inbox.look-failure --> | A test failed and it is yours, or you know its language. | Say whether the reply is correct, or fix the cause. |
| **Test** <!-- inbox.look-test --> | Somebody wrote, corrected or withdrew a test. | Accept it or not. Until then it does not count. |
| **Reserved question** <!-- inbox.look-reserved --> | A draft makes worse a question that its author cannot read. | Send it back with a hint. |
| **The source with less weight** <!-- inbox.look-clash --> | Two documents did not agree. You were asked, or the lighter one was chosen. | Press the value that is right, or say that you have seen it. |
| **A case that cannot go on** <!-- inbox.look-flow --> | A case of OntAll Flows needs help. No rule lets anybody go on, or something is missing. | Open the case and help it, or close it. |
| **New version of a service** <!-- inbox.look-version --> | A backend service runs a version whose cards nobody has signed. | See what it changes, and answer what it asks. |
| **Two texts do not agree** <!-- inbox.look-differs --> | Somebody is writing something that does not say what a piece of yours says. | Say which one is right: the published one, theirs or both, with the reason. It changes no text, so you can still sign it later. |
| **Not published on its day** <!-- inbox.look-late --> | A signed change did not fit any more when its day came. | Open the draft. Customers still have what they had. |
| **Stopped** <!-- inbox.look-stop --> | Something of yours is stopped. | Take it on, and say how it goes on. |
| **Emergency restore** | An earlier version was published without the usual review. | Look at it afterwards, and press **I have looked at it**. |
| **Published change** <!-- inbox.look-published --> | Others published a change in what is yours. | Nothing, or open a draft if it is wrong. |
| **Question** <!-- inbox.look-language --> | A language reviewer does not understand the original. | Answer, or change the original. |
| **Without a proof** <!-- inbox.look-proof --> | A sentence lost its source when a document changed. It is still published. | Open a draft, or say why it stays. |
| **Report** <!-- inbox.look-report --> | Customers or human agents say that a piece is wrong. Those that can do harm go first. | Open a draft, or say why nothing changes. |
| **Finding** <!-- inbox.look-finding --> | Independent control wrote something about a piece or a conversation. | Say what follows from it. |
| **An invented customer** <!-- inbox.look-customer --> | Whoever writes an article of yours does not know whether a reply is right. | Write what is right, and press **Send the answer**. |
| **Not sent to be signed** <!-- inbox.look-not-sent --> | You asked for a signature, and the invented customers found something or did not finish. | Open the draft, and ask again. |

### Why you get it

A contradiction, a report, a sentence without a proof, a case that cannot go on and a new version of a service say **You get it as** and your role, with the rule that sends it to you. <!-- inbox.why -->Press the rule to read it. To send them to somebody else, change that rule: see [Who looks at what happens](../mechanisms/who-looks.md).

## What you can do

| On the screen | What happens | Who may | Can it be undone? |
|---|---|---|---|
| **Review the next one** <!-- inbox.next --> | Opens the first proposal of the list, to decide there. | Whoever has something to sign | It changes nothing |
| **Country**, **Kind of piece**, **Risk** <!-- inbox.filters --> | Filters all the tabs. The address keeps the filters, so you can share it. | Everybody here | Yes, with **Remove the filters** |
| **Still correct** <!-- inbox.still-correct --> | Gives the piece another review date. The text stays as it is, and nothing is published. You say what you checked it against. | Whoever could sign the piece | Another date can be given |
| **Change it** <!-- inbox.expiring-change --> | Opens a draft of the piece that is about to expire. | Whoever may change it | Yes, discard the draft |
| **Create a draft** <!-- inbox.create --> | Opens a draft with the piece of the report, the finding or the published change. The notice leaves your list. | Whoever may change that piece | Yes, discard the draft |
| **Write a new piece** | Opens an empty draft, if the report is about no piece. | Whoever proposes | Yes, discard the draft |
| **Nothing to change** <!-- inbox.nothing --> | Closes the notice with your reason. The reason stays in the history. | Whoever the notice is for | No. A new report opens it again |
| **Answer it**, **Send the answer** | Sends your answer to whoever asked, or your reply to a finding. | Whoever the notice is for | No |
| **I have seen it**, **I have looked at it** | Takes the notice from your list, and notes that you saw it. | Whoever the notice is for | No |

Customers notice none of this. They only notice a change when it is published.

## States and messages

| What you read | Why, and what to do |
|---|---|
| **Overdue since** a date | Its working days have passed. The starting values are 1<!-- = settings.due.high --> for high risk, 2<!-- = settings.due.medium --> for medium and 5<!-- = settings.due.low --> for low. |
| Somebody **has to be told** | It is 2<!-- = desk.inbox.GRACE --> working days late. It names the person who is responsible. They do not sign: they make it move. |
| **You do not sign changes** | You only propose. You see here what became of it. |
| **Nothing with these filters** | There are rows, but the filters hide them. |
| **See how it is now** | Somebody decided before you. It reads the list again. |

## What happens next

A proposal opens in the review, where you approve it, edit it, send it back or reject it. The last signature publishes it. See [Change what customers read](../processes/change-an-answer.md).

If you cover somebody, their proposals reach you when they are overdue. They reach you at once if that person cannot sign them, for example because they wrote them.

## Common questions

### Why can I not approve from the list?

Because whoever signs has to see the text before and after. That is only in the review.

### Why does a proposal that I wrote not appear in For me?

Nobody signs what they have written. It is in **Sent by me**.

### Does pressing Nothing to change tell the customer who reported it?

No. It closes the report inside the company. Human agents do see what was decided, in [Cases](cases.md).

## For whoever maintains it

- `desk/inbox.py` builds every row, and `ORDER` is the order. The page only paints them.
- Nothing is saved as "a row of the inbox". Rows are worked out each time from drafts, reports, stops and the rest, so there is nothing to clean.
- To add a kind of notice: a function that yields rows with their `what`, one more item in `look` of `list_`, and a case in `Seen`, in `web/app/(staff)/inbox/look.tsx`.
- A decision on a report counts for all the equal reports of that moment. Those that arrive later open it again.
- Days are working days of the company, in its time zone.
