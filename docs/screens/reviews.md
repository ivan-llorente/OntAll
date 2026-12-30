---
title: Review
summary: The page where a person reads a change with its proof and decides whether customers get it.
also: [sign, approve, reject, signature, risk, evidence, proof, second pair of eyes]
pages: [reviews]
calls: [desk/review_get, desk/review_decide, desk/review_classify, desk/review_seen, desk/draft_raise_risk]
permissions: [owner, market, risk, language_reviewer]
tables: [signature, signature_needed, signature_request, review_opened, change_told]
code: ["web/app/(staff)/reviews/[[...draft]]/page.tsx", "web/app/(staff)/reviews/[[...draft]]/proposed.tsx", "web/app/(staff)/reviews/[[...draft]]/rules.tsx", "web/app/(staff)/reviews/[[...draft]]/decision.tsx", "web/app/(staff)/reviews/[[...draft]]/shared.ts", web/parts/signing.tsx, web/parts/checked.tsx, desk/signing.py, desk/evidence.py, desk/risk.py]
tests: [tests/test_signing.py, tests/test_inbox.py]
---
## In short

No change reaches customers until a person signs it here. The page puts in order what changes, what proves it, what the chat would answer and whom it affects. The decision comes last. The AI gives no opinion, and nobody signs what they wrote.

## Who can open it

Everybody of the staff can read a review. Only the people who have to sign it see the buttons to decide. You arrive from the [inbox](inbox.md).

## What you see

### Risk

<!-- review.risk -->How risky the change is and why, who asked for the signature and what for. If you see more risk, open **I see more risk** and press **Raise the risk**. Nobody can lower it.

### What changes

<!-- review.changes -->Each text as it is published now and as it is proposed, with what is added and removed marked. If somebody changed it while you were reading, the new part says **New since you opened it**.

- <!-- review.organised -->If something was moved, split or joined, each step comes first, with the sentences that are lost.
- <!-- review.differs -->**What did not agree**: what the author found already said, with both sentences, what was answered and by whom. It also has the notices that nobody answered because the AI says that both can be true. It says so if the AI did not look.
- <!-- review.twin -->If two articles have to give the same figures and they would not any more, a red notice says so.

### What the rule allows

<!-- review.rules -->Only for a policy. It says what is checked, by country, and what would have happened with past decisions. You classify a few cases first. After that you see what the author said of them.

### What proves each sentence

<!-- review.proof -->Each sentence has one of three marks:

- **With a source for it**: a passage proves that sentence.
- **With the source of the whole piece**: the source is of the whole text, not of the sentence.
- **Without a source**: nothing proves it.

### With invented customers

<!-- review.invented -->How many invented customers got the right answer when it was sent, and which ones the author set aside, with their reason. If there are any, tick **I have read it and I agree** before you approve. An article that nobody could compare with a source says so. See [Invented customers](../mechanisms/invented-customers.md).

### What the chat would answer

<!-- review.simulation -->The test questions with their answer of today and the one with the change, by country and language. It is a simulation: no customer sees it.

### The full check

<!-- review.check -->How many test questions improve, stay the same or get worse with the change. If something gets worse, you read who accepts it and why.

### Whom it affects

<!-- review.affects -->Country by country: who takes the change, who has its own text and where it is not offered.

### After your signature

<!-- review.after -->If your signature is enough, when it is published and who will be told.

## What you can do

| On the screen | What happens | Who may | Can it be undone? |
|---|---|---|---|
| **Approve** <!-- review.approve --> | Signs it. If it was the last signature, it is published and customers get it. | Whoever has to sign it | Yes, by going back to the version before |
| **Edit** <!-- review.edit --> | Opens the draft for you to change. You become an author, so another person has to sign. | Whoever has to sign it and may write it | No, you stay as an author |
| **Send back** <!-- review.send-back --> | Asks what has to be put right, and returns it to its authors. | Whoever has to sign it | They can ask again |
| **Reject** <!-- review.reject --> | Asks why, and ends the draft. If somebody proposes the same text again, your reason appears. | Whoever has to sign it | No |
| **Raise the risk** | A higher risk may need more checks before it is signed. | Whoever may propose or sign changes | No |
| **Send my answers** | Sends your classification of the cases of a rule. | Whoever has to sign the rule | No |
| **I have looked at it** <!-- review.seen --> | Says that you know of a change published with the signature of another person. | Whoever was told | No |

### Before you can approve

- <!-- review.evidence -->If the risk is high, say which source proves the sentence that the page shows. If you choose **Nothing sufficient**, you cannot approve it.
- <!-- review.stops -->If the piece is stopped, say whether this version solves it. If it does, the stop ends when it is published.
- <!-- review.agrees -->If somebody said that two texts that look opposite are both right, tick **I agree: both can be told to customers**. If you do not agree, send it back.
- <!-- review.dates -->Choose the day before which it has to be reviewed again, if it needs one.
- If it changes a rule, classify first the cases.

## States and messages

<!-- review.notices -->

| What you read | What it means |
|---|---|
| **Waiting for a signature** | Somebody has to decide. |
| **Signed, not published yet** | It waits for its day, or for another change that goes with it. |
| **Published** | Customers get it. |
| **Sent back** | The authors have to put something right. |
| **Rejected** | It ended without being published. |
| “You have edited this draft, so somebody else signs it.” | You are one of its authors. |
| “It is not what somebody was asked to sign any more.” | It was changed or withdrawn. It comes back when somebody asks again. |
| “Nobody who reviews this language has written it or can sign it.” | It can be published, with a mark that says that no native speaker has reviewed it. |
| A red notice after you decide | It changed meanwhile. Your notes are kept. Read what is new and decide again. |

<!-- review.signatures -->**Signatures** says who has signed and who is missing. While somebody can still decide, it does not say who has already signed, so that it does not influence them.

## What happens next

<!-- review.next -->After you decide, **Review the next one** opens what waits for you now. What you published is a new version, and the people of the list have been told. The whole way is in [Change what customers read](../processes/change-an-answer.md).

## Common questions

### Why can I not approve my own change?

Because the person who wrote it does not see their own mistakes. The product never allows it, whatever the settings say.

### How many people have to sign?

One, unless the settings of the company ask for more. The page says it before you decide.

### Does the AI recommend anything?

No. It only gives facts that code can check: the sources, the tests and the countries.

## For whoever maintains it

- `positions` in `desk/signing.py` works out who has to sign. `decide` checks it again in the same transaction in which it publishes.
- Each decision goes with the revision that the person was reading. If there is another one, the server answers 409 and nothing is signed.
- `desk/risk.py` gives the risk and its reasons. A person can only raise it.
- `desk/evidence.py` decides which sentence a high risk change has to be asked about.
- `replaying.for_whoever_signs` hides what the author said until the sample is classified.
