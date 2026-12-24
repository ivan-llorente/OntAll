---
title: What to fix
summary: What is seen in the conversations of the last seven days, with the most affected customers first.
also: [quality, signals, problems, dashboard, samples, solved, metrics, improve]
pages: [quality]
calls: [desk/quality_list, desk/quality_again, desk/quality_get, desk/quality_set, desk/quality_assign, desk/quality_split, desk/quality_draft, desk/quality_propose, desk/quality_solved, desk/quality_said, desk/quality_read]
tables: [signal_group, signal_run, reading]
code: ["web/app/(staff)/quality/page.tsx", "web/app/(staff)/quality/below.tsx", "web/app/(staff)/quality/[signal]/page.tsx", "web/app/(staff)/quality/shared.tsx", desk/quality.py, desk/signals.py]
tests: [tests/test_quality.py]
---
## In short

This page answers one question: what should be fixed today? It groups what is seen in real conversations, with the most affected customers first. It says what happens, never why. From each group you go to the piece, a draft or the conversations.

## Who can open it

- **Quality** sees everything here.
- **The owner of a department** sees the groups of that department.
- **A reviewer of a language** sees only the replies to read in that language.

What has no department is only for Quality.

## What you see

### The groups

<!-- quality.table -->Each row says what happens, in which country and language, what is known, and the next step. <!-- quality.affected -->It counts customers, not messages, and leaves out the tests. <!-- quality.pages -->There are 25<!-- = desk.quality.ROWS --> rows on each page.

<!-- quality.kinds -->There are seven kinds:

| What you read | What has been seen |
|---|---|
| It is opened a lot and used little | The assistant opens a topic, but the reply rests on something else. |
| No answer was found | The customer passed to a person because there was no answer. |
| Possible unfair refusals | A rule refused something, and later a person could do it. |
| Handovers that do not arrive | The customer read that their case was passed, and there is no record of it. |
| The customer asks again | The customer asked the same after an answer. |
| Marked as not right | The customer said that the reply was not right. |
| It does not understand | It opened this topic, and the reply rested on another one. |

A group appears only when enough customers are affected. For example, customers asking again needs 3.

### What went well

<!-- quality.solved -->“Conversations solved without a person” has a row for each country and language. With fewer than 30<!-- = desk.quality.FEW --> conversations it says how many, and not a percentage.

A conversation counts as solved when three things are true. It ended without passing to a person. Nobody marked a reply as not right. The customer did not come back about the same in 7 days. That is why the figures are of the conversations that ended between 7 and 14 days ago. Visitors are left out.

### Is it well said?

<!-- quality.said -->Each reviewer reads up to 5<!-- = desk.signals.SAMPLE --> conversations a week in their language. Here is what they said in the last 90 days.

### Signatures that are too quick

<!-- quality.quick -->How long people take from opening a change to deciding on it. It is only for Quality. It only shows whoever has signed more than 20<!-- = desk.quality.SIGNED --> in 90 days. A short time does not say that a signature was wrong.

### One group

- <!-- signal.head -->At the top is what is seen and how many customers it affects, with a link to the piece.
- <!-- signal.examples -->Below are the conversations, with the customer's words. Personal data is hidden. Only whoever may read conversations can open the whole of one.

## What you can do

### In the list

| On the screen | What happens | Who may | Can it be undone? |
|---|---|---|---|
| “To look at”, “Being fixed”, “Not a problem” <!-- quality.states --> | Shows the groups in that state. Each one has its total. | Quality and owners | Nothing changes |
| **Look again now** <!-- quality.again --> | Counts at once. By itself it counts every hour, if something has happened. | Quality and owners | Nothing changes |
| **Show the invented ones** <!-- quality.invented --> | Shows conversations made for trying the page. They are never mixed with the real ones. | Quality and owners | Yes, untick it |
| “Yes”, “No”, “I do not know” <!-- quality.solved-sample --> | Says whether a conversation of the sample was really solved. | Quality | No, each one is read once |
| “Well said”, “It is understood, but nobody would say it”, “Wrong” | Says how a reply sounds. | A reviewer of that language | No, each one is read once |
| “Well decided”, “It should not have been signed”, “I do not know” <!-- quality.quick-sample --> | Says what you think of a signature chosen by chance. It changes nothing of what is published. | Quality, and never of your own | No, each one is read once |

<!-- quality.next-step -->The last column has the next step. It depends on what happens: **See the draft**, **Create a draft**, **Propose an article**, **Read the case**, **See the topic**, **See the trace**, **See examples** or **See how it is found**.

### In a group

| On the screen | What happens | Who may | Can it be undone? |
|---|---|---|---|
| **See the piece** | Opens the piece that the group is about. | Everybody who sees the group | Nothing changes |
| **Create a draft** <!-- signal.draft --> | Opens a draft with the piece. The group goes to “Being fixed”. | Whoever may change that piece | Yes, discard the draft |
| **Propose an article** <!-- signal.propose --> | Opens a draft with what customers asked and a gap where the answer goes. The owner of the topic is asked for the source. Nobody invents the answer. | Whoever may propose in that topic | Yes, discard the draft |
| **Assign** <!-- signal.assign --> | That person finds it in their inbox. | Whoever sees the group | Yes, assign it to “Nobody” |
| **It is not a problem** <!-- signal.not-problem --> | Sets it aside, with your reason. It comes back only if it grows by half or more. | Whoever sees the group | Yes, **Look at it again** |
| **It is being fixed there** <!-- signal.fixing --> | Joins the group with a draft that exists. You find it under **It is already being fixed**. | Whoever sees the group | Yes, **Look at it again** |
| **Look at it again** <!-- signal.again --> | Goes back to “To look at”. | Whoever sees the group | Yes |
| **Take the chosen ones to a group of their own** <!-- signal.split --> | Separates the conversations that are about something else. At least one has to stay. | Whoever sees the group | No |

None of this is seen by customers.

## States and messages

| What you read | What it means |
|---|---|
| “It is back: it has grown by half” <!-- quality.back --> | Somebody said that it was not a problem, and now it affects many more customers. |
| “After the change of 3 Dec 2026” <!-- quality.fixed --> | A change was published to fix it. Only what came later is counted. |
| “Split by hand” | Somebody took these conversations out of another group. |
| “Too soon to know” | The 7 days have not passed yet. |
| “No data yet. It is not a zero.” | Nobody has had a conversation there. |
| “This is not there any more” | Nothing like it has been seen in the last 7 days. |
| Somebody has decided on it meanwhile <!-- signal.stale --> | Press **See how it is now**. Nothing of yours was saved. |

## What happens next

When you create a draft, the group waits in “Being fixed”. When the draft is published, only later conversations are counted. If the problem goes on, the group appears again with the date of the change.

## Common questions

### Why does it not say the cause?

Because the count does not know it. A topic that is opened a lot and used little may have a bad description, or may lack an answer. Reading the conversations tells you.

### Is a high “solved” figure good?

Not by itself. A customer may give up without saying so. That is why somebody reads a sample every week.

### Can I see who the customers are?

No. It shows what they wrote with their data hidden.

## For whoever maintains it

- `desk/signals.py` counts once an hour, only if there is something new. It calls no model.
- `LEAST` in that file says from how many customers each kind is shown. The figures are a proposal, to be adjusted with real conversations.
- A group keeps its identity between two counts, so what people decided about it stays.
- `uv run python measure.py --conversations 500` makes invented conversations. They live in a space of their own.
- `effect()` in `desk/quality.py` compares the 14 days before a version with the 14 after. The page of versions uses it.
