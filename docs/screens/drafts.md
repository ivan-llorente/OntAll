---
title: Drafts
summary: Where every change of the content is written, tested and sent to be signed, without customers seeing it.
also: [edit, write, new article, propose, AI proposal, move, split, join, test, full check, ask for a signature, gap]
pages: [drafts]
calls: [desk/draft_new, desk/draft_list, desk/draft_get, desk/draft_put, desk/draft_undo, desk/draft_settle, desk/draft_remove, desk/draft_discard, desk/draft_alternative, desk/draft_test, desk/draft_test_get, desk/draft_test_stop, desk/draft_verdict, desk/draft_accept_loss, desk/draft_risk, desk/draft_ask, desk/draft_withdraw, desk/draft_alone, desk/draft_raise_risk, desk/propose, desk/propose_get, desk/propose_use, desk/propose_discard, desk/organise_get, desk/organise_try, desk/organise_divide, desk/organise_save, desk/organise_undo, desk/organise_tests, desk/organise_belongs, desk/check_get, desk/check_start, desk/check_stop, desk/check_reason, desk/hint_save, desk/piece_open, desk/extract_passages]
permissions: [owner, market, quality]
tables: [draft, draft_author, draft_edit, draft_step, draft_alternative, draft_test, draft_answer, proposal, full_check, check_reason, hint, piece_opened]
code: [web/parts/signature.tsx, web/parts/disagree.tsx, "web/app/(staff)/drafts/page.tsx", "web/app/(staff)/drafts/shared.tsx", "web/app/(staff)/drafts/new/page.tsx", "web/app/(staff)/drafts/[draft]/page.tsx", "web/app/(staff)/drafts/[draft]/writing.ts", "web/app/(staff)/drafts/[draft]/fields.tsx", "web/app/(staff)/drafts/[draft]/said.tsx", "web/app/(staff)/drafts/[draft]/side.tsx", "web/app/(staff)/drafts/[draft]/wish.tsx", "web/app/(staff)/drafts/[draft]/check/page.tsx", "web/app/(staff)/drafts/[draft]/reorganise/page.tsx", "web/app/(staff)/drafts/[draft]/reorganise/forms.tsx", "web/app/(staff)/drafts/[draft]/reorganise/shared.tsx", web/parts/improve.tsx, web/parts/checked.tsx, desk/drafts.py, desk/proposing.py, desk/testing.py, desk/organise.py, desk/reorganising.py, desk/full_check.py, desk/reserved.py]
tests: [tests/test_drafts.py, tests/test_proposing.py, tests/test_testing.py, tests/test_organising.py, tests/test_full_check.py]
---
## In short

A draft holds changes that customers do not see yet. You write by hand or ask the AI for a proposal, test the draft against what is published, and ask for a signature. One draft can change several pieces, and they are all published at once.

## Who can open it

Everybody of the staff can read any draft. To write you need permission to propose changes of that piece, there. A reviewer of a country can only change what that country says.

## What you see

### The list

- <!-- drafts.tabs -->**Yours** and **Everybody's**.
- <!-- drafts.state -->A mark if the draft is waiting for a signature, was sent back or is signed for a day.
- <!-- drafts.ai -->The author is “The AI” when a document was turned into pieces and nobody has edited them.
- <!-- drafts.links -->Links to the [inbox](inbox.md) and to write a new one.

### One draft

- <!-- draft.notices -->At the top, what you have to know: where it came from, whether it goes back to a version, or that it waits for a signature.
- <!-- draft.fields -->Every field of the piece. One that changed says so, with the text before and after.
- <!-- draft.topic-text -->For an article, the description of its topic, in the same draft.
- <!-- draft.sources -->Where each fact comes from: the source, what it proves and for which sentence.
- <!-- draft.differs -->Below the text, whether it says something else than what is already said, with both sentences. It appears when you leave the field, or when you open the draft. If the AI says why both can be true, it does not stop you. Each time that the AI looks it costs a little money, and a company can turn it off in [Settings](settings.md).
- <!-- draft.relations -->What the piece needs or goes with.
- <!-- draft.texts -->Changes of words and fixed texts, side by side. They are written in [Words and texts](words.md).
- <!-- draft.policy -->For a policy or an action, a link to its own editor.

At the side:

- <!-- draft.documents -->**What the documents say**, if the piece came from documents.
- <!-- draft.authors -->What the draft has, and who has written it. They cannot sign it.
- <!-- draft.variants -->Which countries have a text of their own that does not change with this.
- <!-- draft.checklist -->**Before somebody signs it**: what is left to put right, and what nobody has looked at.
- <!-- draft.assistant -->**What the assistant will see**: the line of the topic, the topics most like it and the articles in each country.

### The full check

- <!-- check.price -->How many questions it asks, how many times, and between which prices.
- <!-- check.figures -->How many questions improve, stay the same, are not clear or get worse.
- <!-- check.blocks -->**What blocks it**: critical questions that get worse. No reason is enough, so try another wording.
- <!-- check.reason -->**What needs a reason**: other questions that get worse. You can explain why you accept it.
- <!-- check.changes -->**What changes**: each question before and after, with a link to all the replies.
- <!-- check.reserved -->Reserved questions appear without their words, so that nobody writes only to pass them. **Show reserved ones** is for whoever may see them, and it is noted.

## What you can do

### Write

| On the screen | What happens | Who may | Can it be undone? |
|---|---|---|---|
| **Start writing** <!-- draft-new.kind --> | Begins an article, a topic or a review, with its department and its name. A review says who looks at something that happens. <!-- draft-new.into -->From inside a draft, it goes in that same draft. | Whoever may propose there | Yes, discard it |
| Type in a field <!-- draft.autosave --> | It saves by itself a second after you stop, and says so at the bottom. | Whoever may change the piece | Yes, **Undo** on each field |
| **I am missing a fact**, **Put it in the text** <!-- draft.gaps --> | Writes a visible gap that says what is missing. With a gap it cannot be published. | The same | Yes |
| **Add the source** | Takes you to the source, from the gap that needs it. | The same | Nothing changes |
| **Go back to the common one** <!-- draft.countries --> | The country says what the rest say. You can also give it its own answer, or not offer the piece there. | Whoever may change that country | Yes, **Undo** |
| **Undo everything in this piece** <!-- draft.undo-all --> | Leaves the piece as it is published. | Whoever may change it | No |
| **Take it out of the draft** <!-- draft.take-out --> | A new piece leaves the draft. | The same | No |
| “Remove this” article, or another piece <!-- draft.remove --> | Asks to remove a published piece. If others need it or tests use it, you see which: **Remove it anyway** or **Keep it**. | The same | Yes, until it is signed |
| **Search**, in “Add another piece” <!-- draft.add --> | Opens another piece in this same draft. **Remove** takes out a source or a relation of a piece. | The same | Yes |
| **Save and continue later** <!-- draft.later --> | Saves and goes to the list. | Whoever writes | Nothing changes |
| **Discard the draft**, **Yes, discard it** <!-- draft.discard --> | Everything in it is lost. | Whoever began it | No |

<!-- draft.versions -->**Versions** opens the history of the piece. <!-- draft.two-topics -->If you came to tell two topics apart, two buttons take you from one to the other.

### Answer what does not agree

Each notice has the answers that you can give. What each one does is in [Something else is already said](../mechanisms/disagreements.md).

| On the screen | What happens | Who may | Can it be undone? |
|---|---|---|---|
| “… is right” <!-- draft-differs.published --> | Your text takes the published fact. | Whoever may change the article | Yes, write it again |
| **Make mine the new version**, **Make it the new version** <!-- draft-differs.version --> | Your text goes to the article that exists, and yours leaves the draft. You see first what would not be said any more. | Whoever may change both | Yes, **Go back to two articles** |
| “Keep both, with …” <!-- draft-differs.both --> | The other piece takes your fact, in this same draft. | Whoever may change both | Yes, **Undo** there |
| **Both are right**, **Save it** <!-- draft-differs.right --> | You say what the difference is. Whoever signs has to agree. | Whoever may change the article | Yes, choose another answer |
| **I do not know, ask its owner**, **Ask** <!-- draft-differs.ask --> | It arrives in the inbox of the owners of the other piece. The draft waits. | Whoever may change the article | Yes, answer it yourself |
| **Use the one that exists** <!-- draft-differs.duplicate --> | It is already said, so your new article leaves the draft. | Whoever may change the article | No |

### Ask the AI for a change

| On the screen | What happens | Who may | Can it be undone? |
|---|---|---|---|
| **Propose** <!-- draft-propose.ask --> | The model writes a proposal of what you ask in your words, up to 2,000 letters. It costs money, and the page says how much. <!-- draft-propose.suggested -->There are requests ready to press. | Whoever may change the piece | Nothing changes yet |
| **Use this one** <!-- draft-propose.use --> | Puts the text in the draft. | The same | Yes, **Undo** on each field |
| **Adjust it** | Puts it in the draft and takes you to the field, to finish it by hand. | The same | Yes |
| **Discard**, **Discard both** | Forgets the proposal. | The same | No |

- <!-- draft-propose.result -->It may give one proposal, two options, a gap, two things that should go apart, or say that it would not change it.
- <!-- draft-propose.facts -->Code reads the proposal. A figure without a source becomes a gap, and it says what is no longer said.
- <!-- draft-propose.origin -->It lists where each fact comes from.

### Organise it

<!-- draft.organise-link -->**Move, split or join** opens a page of its own, from an article of a draft.

| On the screen | What happens | Who may | Can it be undone? |
|---|---|---|---|
| **Move to another topic** <!-- organise.move --> | Moves one article or several, also to a new topic. If a topic is left empty, you can remove it. | Whoever may change all of it | Yes |
| **Split in two** <!-- organise.split --> | You say where each sentence, question and test goes. The first keeps its history. | The same | Yes |
| **Propose a division** <!-- organise.divide --> | The model proposes where each sentence goes. It costs money. | The same | Nothing is saved yet |
| **Join two** <!-- organise.join --> | You choose which one stays and what each country keeps. Figures that differ are marked. | The same | Yes |
| **Give a country its own answer** <!-- organise.own --> | Writes a text only for that country. | Whoever may change that country | Yes |
| **Save in the draft and test** <!-- organise.save --> | Puts it in the draft. | The same | Yes, **Undo this change** |
| **Undo this change**, **Undo it all**, **Leave it** <!-- organise.undo --> | Undoes the whole step. If something was changed on top, you see what would be lost first. | Whoever may change it | No |
| **Say which**, **Save** <!-- organise.tests --> | Says to which half each test belongs. | The same | Yes |

<!-- organise.before-after -->While you choose, the page shows how each piece is left. <!-- organise.look -->At the side it says what to look at first, what will not be said any more and what is updated by itself.

### Test it

**Does it improve?**, at the bottom of the page, takes you to this panel.

| On the screen | What happens | Who may | Can it be undone? |
|---|---|---|---|
| “Test it”, with its price <!-- draft-test.run --> | Asks phrases of customers and whole questions, with the draft and with what is published. It calls the model and costs money. | Whoever may propose changes | What was asked is paid |
| **Stop** <!-- draft-test.progress --> | Ends it. What was done is kept, and you can go on with the rest. | The same | Go on later |
| “Add another topic”, **Take out** <!-- draft-test.neighbours --> | Changes which neighbouring topics are asked. | The same | Yes |
| **Better**, **Same**, **Worse** <!-- draft-test.answers --> | You say whether the new answer is better. **Save the note** adds why. | The same | Yes, change it |
| **Save the explanation** <!-- draft-test.lost --> | Says why you accept that something gets worse. Whoever signs reads it. | Whoever may propose changes | Yes, change it |
| “Try another wording” <!-- draft-test.alternative --> | Keeps two versions of the description, to test both. **Use this one** chooses. | Whoever may change the topic | Yes |
| **Check the draft**, **Check it again** <!-- check.run --> | Asks all the tests several times, with the draft and without it. It calls the model and costs money. | Whoever wrote the draft | What was asked is paid |
| **Save the reason** | Explains a question that gets worse. | Whoever wrote the draft | Yes, change it |
| “Send back … with a hint” <!-- check.hint --> | Returns the draft and says what fails in a reserved question, without copying it. If you copy it, choose **Write it in another way** or **Send it, and stop reserving the question**. | Quality | No |

<!-- draft-test.price -->**What it asks** lists it all before you pay. <!-- check.progress -->What a check has already asked is not paid twice.

### With invented customers

<!-- draft.invented -->A moment after you stop writing an article, some invented customers ask the assistant about it. Their replies are compared with the source. The first time that you ask for a signature, all of them ask. See [Invented customers](../mechanisms/invented-customers.md).

| On the screen | What happens | Who may | Can it be undone? |
|---|---|---|---|
| **Correct the text** <!-- draft.invented-answers --> | Takes you to the article. When you stop writing, they ask again. | Whoever wrote the draft | Nothing changes yet |
| **The customer is wrong** | You say why what it expected is not right. Whoever signs has to agree. | The same | Yes, **Take back the answer** |
| **I accept it** | You say why it is fine. It is not there if a figure fails, or in topics of scams or money. | The same | Yes, **Take back the answer** |
| **I do not know, ask its owner** | Whoever answers for the topic reads it in their inbox. The draft waits. | The same | Yes, **Take back the answer** |
| **Ask what is missing now** <!-- draft.invented-start --> | Starts them without waiting. It calls the model and costs money. | The same | What was asked is paid |
| **Stop** | Ends the round. What was done is kept. | The same | Go on later |
| **Go on all the same** <!-- draft.invented-limit --> | Lets this round go over the limit of the company. | The same | What was asked is paid |

<!-- draft.invented-source -->If the article has no source that can be read, nobody can compare it. Look at its figures and conditions one by one, and confirm them.

### Ask for a signature

| On the screen | What happens | Who may | Can it be undone? |
|---|---|---|---|
| **Raise the risk** <!-- draft-ask.risk --> | Says that the change is riskier than code thinks. Nobody can lower it. | Whoever may propose or sign | No |
| **Ask for a signature** <!-- draft-ask.send --> | Sends it to the people named, with <!-- draft-ask.reason -->your reason for the change. | Whoever wrote the draft | Yes, withdraw it |
| “Publish with the original” <!-- draft-ask.original --> | For the text of a country: publishes it at the same time as the original that is changing. | The same | Yes, before you send it |
| **Withdraw the request**, **Withdraw it** <!-- draft-ask.withdraw --> | The request ends and you can go on writing. | Whoever wrote or sent it | Yes, ask again |
| **Publish it without them** | If the signature of some countries blocks the rest, publishes the others now. | Whoever wrote or signed it | No |

- <!-- draft-ask.who -->You see who can sign, and in which order if there are several.
- <!-- draft-ask.invented -->If the invented customers have not finished, they ask first. If all goes well, it is sent by itself. If not, you see it in your inbox.
- <!-- draft-ask.day -->If the draft is for a day, it can be signed now and is published when that day begins.
- <!-- draft-ask.left -->What is still missing appears here, with the link to the full check.
- <!-- draft-ask.unopened -->If the AI wrote pieces that nobody has opened, choose **Open them first** or **Send them anyway**.

## States and messages

| What you read | What to do |
|---|---|
| “What could not be saved” is still in the field <!-- draft.unsaved --> | It stays in your browser. It is saved the next time that the server answers. |
| Somebody “changed this draft” <!-- draft.conflict --> | Two people wrote the same piece. Choose which text stays for each part, and press **Save what I have chosen**. |
| “If you change something, the request is withdrawn” <!-- draft.withdraws --> | It waits for a signature. You can read it, or change it and ask again. |
| “See it as it is now” | Somebody changed the draft while you were organising it. **See it as it is now** opens the page again. |
| “This does not say what is published” <!-- draft.differs-left --> | Answer it below the field. Until then it cannot be signed. |
| “The AI has not looked at this text yet” <!-- draft.not-looked --> | Only figures were compared. It looks when you leave the field. If it fails, leave the field again. |
| Another draft changes the same piece <!-- draft.other-drafts --> | Open it and agree with its author. |
| “The published version has changed since you began” <!-- draft.published-changed --> | Choose: **Keep my changes on top of it**, or **Leave the published one**. |
| A red text under a field <!-- draft.problems --> | It cannot be published until you put that right. |
| “This piece has changed since you asked” <!-- draft-propose.stale --> | The proposal is of an earlier text. Ask again. |
| “This says little” <!-- draft-test.few --> | There are few phrases. Write more in [How topics are found](finding.md). |
| “Count what is stopped now” <!-- draft-test.stopped --> | If you tick it, the test answers as the chat does today. That result cannot be sent to sign. |
| “Before … phrases, now …” <!-- draft-test.found --> | How many phrases opened the right topic, before and now. |
| “The previous result no longer counts” <!-- draft-test.old --> | You changed the text. Test it again. |
| No native reviewer, or a high risk sentence without a source <!-- draft-ask.warnings --> | You can send it, but whoever signs may not be able to approve it. The same text rejected before also appears here. |
| It was sent back or rejected <!-- draft-ask.back --> | The reason is there, and the hint of Quality if there is one. |

<!-- check.states -->The full check may say that it is not needed, not done, out of date, blocked, waiting for a reason, or fine. While it is out of date, blocked or waiting for a reason, you cannot ask for the signature.

## What happens next

The request arrives in the [inbox](inbox.md) of whoever can sign, who opens the [review](reviews.md). When it is signed, it is published for everybody at once, and each piece gets a new [version](versions.md).

<!-- draft-propose.record -->What you used of the AI is kept with the draft, so whoever signs knows it.

## Common questions

### Can two people write in the same draft?

Yes. Both are authors, so neither can sign it.

### Can the AI publish anything?

No. It only proposes a text. A person puts it in the draft, and another person signs it.

### Do I have to test every change?

Not always. If the change does not move which topic opens or what an article says, there is nothing to test. The panel says what is missing.

## For whoever maintains it

- Each save carries the revision that the page had. If there is another one, the server answers 409 with what is different.
- `testing.ready` and `full_check.ready` decide whether a draft can be sent. `signing.ask` asks both.
- The draft is tested as a release that is not active, made with the same code as the real one.
- `desk/reorganising.py` works out a move, a split or a join. Each step is a row of `draft_step`, so it can be undone whole.
- Any new reply that carries a test question has to go through `desk/reserved.py`.
- `desk/writing.md` is what the model is told when it proposes a text.
