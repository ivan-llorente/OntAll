---
title: Sources
summary: The company's documents, how much each one weighs, and how they become pieces that somebody signs.
also: [documents, files, upload, weight, passages, clash, contradiction, extraction, versions of a document]
pages: [sources]
calls: [desk/source_list, desk/source_form, desk/source_get, desk/source_read, desk/source_add, desk/source_set, desk/source_use, desk/source_compare, desk/source_apply, desk/topic_queue, desk/extract_plan, desk/extract_start, desk/extract_state, desk/extract_stop, desk/extract_review, desk/clash_list, desk/clash_settle, desk/clash_ask, desk/clash_apart, desk/loose_count, desk/loose_list, desk/loose_decide]
tables: [source, source_version, source_file, passage, passage_read, extraction, evidence, clash, clash_use, loose_passage]
code: ["web/app/(staff)/sources/page.tsx", "web/app/(staff)/sources/new/page.tsx", "web/app/(staff)/sources/[source]/page.tsx", "web/app/(staff)/sources/describe.tsx", "web/app/(staff)/sources/shared.tsx", "web/app/(staff)/sources/turn.tsx", "web/app/(staff)/sources/review/[topic]/page.tsx", "web/app/(staff)/sources/loose/page.tsx", "web/app/(staff)/sources/kinds.ts", "web/app/(staff)/sources/affected.tsx", desk/sources.py, desk/reading.py, desk/hiding.py, desk/extracting.py, desk/settling.py, desk/clashes.py, desk/updating.py]
tests: [tests/test_sources.py, tests/test_extracting.py, tests/test_clashes.py]
---
## In short

This is where the company's documents come in. You say how much each document weighs. The AI reads its passages and writes drafts of pieces, each sentence with its proof. A person settles what the documents contradict, and another one signs. The chat never answers from a document.

## Who can open it

Everybody of the staff can see the list. A source with internal content is only read by people with a permission in its department.

- **To add a document:** the owner of the department, or whoever administers access.
- **To say how much it weighs, and to turn it into pieces:** only the owner of the department, in every country where the document applies.

## What you see

### All the sources

- <!-- sources.filter -->**Department** shows the documents of one team or of all.
- <!-- sources.metrics -->The figures say how many sources there are, how many are in use, how many wait for their weight and how many no longer count.
- <!-- sources.table -->The table has each document with its weight, its state, its language and countries, its last change and how many pieces came out of it.
- <!-- sources.queue -->“Where to start” orders the topics by what customers ask about most. It counts test phrases and tickets, not real conversations.
- <!-- sources.loose-link -->A link takes you to the passages without a place, and says whether somebody asks you about one.

### The three weights

<!-- sources.weights -->

| Weight | What it means | For example |
|---|---|---|
| Rules | It wins if there is a clash. | Terms, prices, regulations |
| Helps | It explains, but sets no prices or requirements. | Manuals, web pages |
| Signal only | It points out that something is missing. It proves nothing. | Conversations, tickets, notes |

### One source

- <!-- source.passages -->Its passages, each with its place in the document: page, sheet, row or minute. If a passage calls a note, the note is under it. The side says how many pieces came out of it, and their topics.
- <!-- source.versions -->Its versions, who added each one, and which one counts today.
- Its countries, language, dates and file, and which source it replaces.

### The review of a topic

<!-- source-review.sides -->On one side is what the documents say. On the other is what the chat would know. The same number joins a passage with the sentences that it proves: press it and both light up.

- <!-- source-review.tabs -->If the topic has several drafts, there is a tab for each one.
- <!-- source-review.marks -->Some sentences have a mark: “Without a document”, “Already published, without a document”, “Something is missing” or “Without a source that rules”.
- <!-- source-review.risk -->Each piece says whether it is new, and its risk with the reason.
- <!-- source-review.opened -->It says how many pieces you have not opened yet.
- <!-- source-review.rules -->“Rules and actions” are the ones that the documents describe. They are not in the draft: a person writes their conditions.
- <!-- source-review.out -->“What code took out” is what the AI wrote and the program refused, with the reason.
- <!-- source-review.same -->The pieces that already say the same are apart, because they do not change.

### The passages without a place

These say something, and no piece uses them. <!-- loose.counts -->The figures at the top say how many are without a place, used, not knowledge, history, or for later.

## What you can do

### Add a document

| On the screen | What happens | Who may | Can it be undone? |
|---|---|---|---|
| **Add a source** <!-- source-new.input --> | Opens the form. Choose a file of up to 20 MB, or paste the text. | Whoever may add sources | Nothing is saved yet |
| **Read it** <!-- source-new.read --> | Shows the passages that were read, for you to see whether anything is missing. It does not call the AI. | The same | Nothing is saved yet |
| **Hide it** <!-- source-new.hide --> | Hides what you write as well as what the program found. Untick something found if it is not a customer's. | The same | Yes, before you save |
| “I have looked at the passages…” <!-- source-new.looked --> | Without it nothing is saved. The program does not find every name. | The same | Yes, before you save |
| Name, department, language, countries, dates <!-- source-new.describe --> | Says what the document is. **Choose these** takes the countries that the document names. | The same | Yes, correct it later |
| “Does it replace another source?” <!-- source-new.replaces --> | From the day this one counts, the other is only history. | The owner of the other one | Stop using this one |
| **Save the source**, **Save the version** | Keeps the document and its passages. | The same | Yes, **Stop using it** |

The files it reads are PDF with text, DOCX, HTML, Markdown, TXT, CSV, XLSX, EML, VTT and JSON of messages.

If customers' data was hidden, the document can only be “Signal only”, and the file itself is not kept.

### Look after a source

| On the screen | What happens | Who may | Can it be undone? |
|---|---|---|---|
| **Save the weight**, **Change the weight** <!-- source.weigh --> | Says how much it weighs. Without it, the document is not used. | The owner of its department | Yes, change it |
| **Correct what is said of it** <!-- source.correct --> | Changes its name, countries, language or dates. **Save** keeps it. | Whoever may add it. With a weight, only the owner | Yes |
| “Does it have internal content?” <!-- source.internal --> | Only people of its department will read it. | The same | Yes |
| **Add a version** <!-- source.add-version --> | Loads the new text of the same document. You see which passages changed before you save. | The same | No, but you can add another |
| **Stop using it**, **Use it again** <!-- source.use --> | Nothing new comes out of it. What is published stays. | To stop, whoever may add it. To use it again once it has a weight, the owner | Yes, with the other button |
| **Show more** | Brings more passages. | Everybody who may read it | Nothing changes |

### Turn it into pieces

| On the screen | What happens | Who may | Can it be undone? |
|---|---|---|---|
| **Turn into pieces** <!-- source.turn --> | The AI reads the passages and writes a draft for each topic. You see before how much there is and about how much it costs. **It costs money.** | The owner of the department | Yes, discard the drafts |
| **Stop** | Stops when the call that has begun finishes. What is done is kept. | Any owner | <!-- source.turn-resume -->Yes. Start again and it goes on, without paying twice |
| “Change 3 pieces” <!-- source.update --> | After a new version, writes again the pieces that it touches. **It costs money**, unless only a link changes. | The owner of the department | Yes, discard the drafts |
| **Tell their owners** | The version changes no text, but some sentence has lost its proof. Its owner is told. | The owner of the department | No |

<!-- source.update-day -->If a version is valid from a later day, its drafts can be signed now. They are published when that day begins.

### Review what came out

| On the screen | What happens | Who may | Can it be undone? |
|---|---|---|---|
| **Change it** <!-- source-review.change --> | Opens that piece in its draft. | Whoever may change the piece | Yes |
| **Open the draft**, **See the topic** | Goes to the draft or to the topic. | Everybody | Nothing changes |
| “Set apart those that wait” <!-- source-review.apart --> | The pieces that wait for an answer go to another draft. The rest can go on. | Whoever may change those pieces | No |
| “Send the 5 pieces to be signed” <!-- source-review.send --> | Asks for the signature, as in any draft. | Whoever may ask in a draft | Yes, withdraw it |
| “Next topic” <!-- source-review.next --> | Goes to the next one of the queue. | Everybody | Nothing changes |

### Settle a clash

<!-- clashes.see -->When two documents say different things, the page asks which one is right. Each answer has the document that says it, and its weight. Until somebody answers, the pieces that say it cannot be sent to be signed.

| On the screen | What happens | Who may | Can it be undone? |
|---|---|---|---|
| Press a value <!-- clashes.choose --> | It is written in every piece that says it. | The owner of the department, or Risk | Yes, until one of those pieces is signed |
| “Use 14 days” | The value of a document with less weight stays. You must choose another document that supports it, and Risk is told. | The same | The same |
| **I do not know, ask** and the role <!-- clashes.ask --> | Whoever looks at contradictions gets the question. In the invented companies, Risk and compliance. The pieces wait. | The owner of the department | No |

- <!-- clashes.other -->“Somebody does it another way” is not a question. A signal, such as a ticket, says something different. Nothing changes, but the department should know.
- <!-- clashes.settled -->“Answered” says what was decided, by whom and when, and which document supports it.

### Give a passage a place

| On the screen | What happens | Who may | Can it be undone? |
|---|---|---|---|
| **Create a piece** <!-- loose.create --> | Opens a draft of an article. Write what a customer would ask, choose the topic and press **Create it**. | Whoever may propose there | Yes, discard the draft |
| **Add it to an existing one** <!-- loose.existing --> | Opens a draft of the piece that you choose. | Whoever may propose there | Yes, discard the draft |
| **It is not knowledge** <!-- loose.not-knowledge --> | Takes it out of the list. | The owner of the department, or whoever was asked | No |
| **Ask somebody** <!-- loose.ask --> | They see it at the top of this page. | Whoever may propose something | Yes, ask another person |
| **No kind of piece fits** <!-- loose.none --> | Notes it. If they are many, the assistant may need a new kind. It stays in the list. | The owner of the department, or whoever was asked | Yes, give it a place |

## States and messages

<!-- source.notices -->

| State of a source | What it means |
|---|---|
| In use | It has a weight, and its dates include today. |
| Waiting for its weight | It cannot be used until somebody of its department says how much it weighs. |
| Not valid yet | Its passages do not count until its day comes. |
| No longer valid | Its passages only count as history. |
| Replaced by another | Another source took its place. |
| Not used any more | Somebody stopped it. |

| What you read | What to do |
|---|---|
| “This document is already loaded” <!-- source-new.already --> | It is exactly the same file. Follow the link to see it. |
| “Page 4 has no text. It may be an image.” | Load a version with text, or paste what it says. |
| “It has customers' data, so it can only be a signal.” | If the data is not a customer's, untick it. If it is, choose “Signal only”. |
| “Price not known yet” | It is the first time with this model. It will be known after it. |
| “Another test is running now.” | The program does one at a time. Wait until it finishes. |
| Somebody answered before you | Press **See how it is now**. |

## What happens next

Each topic has a draft. Its author reads the pieces beside the passages, settles the clashes and asks for the signature. From there it goes on as in [Change what customers read](../processes/change-an-answer.md).

## Common questions

### Does the chat read the documents?

No. It only reads pieces that somebody has signed. The documents are the proof behind them.

### If I stop a source, does something change for customers?

No. What is published stays. Only nothing new comes out of that document. To take something away from customers at once, stop the piece.

### Why does a new version not change the pieces by itself?

Because a person has to sign what changes. The page tells you which sentences are touched, and writes the drafts when you say so.

### Who decides which document wins?

The department, when it gives the weight. The AI never decides it. In a clash, a person chooses the value.

## For whoever maintains it

- `desk/reading.py` turns each kind of file into passages with their place. It does not call the model.
- `desk/hiding.py` finds customers' data. The original file is saved only when nothing was hidden.
- `desk/extracting.py` calls the model twice: once to understand each passage and once to write each topic. What a passage said is kept, so it is not paid for again unless the model or `VERSION` changes.
- `desk/proving.py` checks what the model wrote against the passages, and takes out what has no proof.
- `desk/clashes.py` joins the values that do not agree. What is published weighs like “Helps”.
- `desk/updating.py` compares two versions of a document by the text of each passage. A passage that only moved is the same.
- `uv run python load.py banco-alisio --sources` loads the invented documents.
