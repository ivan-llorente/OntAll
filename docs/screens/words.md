---
title: Words and texts
summary: What customers call each thing, and what the program says word for word, in every language.
also: [vocabulary, synonyms, translation, languages, native speaker, fixed texts, emergency, reviewer]
pages: [words]
calls: [desk/words_list, desk/words_texts, desk/words_text, desk/words_review, desk/words_check, desk/words_put, desk/words_say, desk/words_ask]
permissions: [language_reviewer]
tables: [text_review, text_question]
kinds: [concept]
code: ["web/app/(staff)/words/page.tsx", "web/app/(staff)/words/concept/[concept]/page.tsx", "web/app/(staff)/words/texts/page.tsx", "web/app/(staff)/words/text/[text]/page.tsx", "web/app/(staff)/words/review/[language]/page.tsx", "web/app/(staff)/words/listed.tsx", "web/app/(staff)/words/writer.tsx", "web/app/(staff)/words/shared.tsx", desk/words.py, desk/languages.py, assistant/texts.py]
tests: [tests/test_words.py]
---
## In short

Two things live here. The words of customers help the assistant to know what they are talking about. The fixed texts are what the program says letter for letter, such as a confirmation or an emergency. Both exist in every language, and a native speaker can say whether they are right.

## Who can open it

Everybody with a permission in the company can read them. To write you need permission to propose changes. A reviewer of a language can also write in that language, and is the only one who can say that a text is well said.

## What you see

### Words of customers

<!-- words.list -->A table with each concept and its words in every language. It begins with 60 rows. <!-- words.search -->You can search, and filter by department and language.

Inside a concept, the first word of each language is also the name that customers read. The rest only help the assistant.

### Fixed texts

<!-- words.texts-link -->What the program says, with the original in English and where customers see it. <!-- texts.filters -->You can filter by where it is used, language and state.

- <!-- texts.emergency -->**Emergency** marks what is said when somebody may be in danger. Those come first.
- <!-- text.languages -->Inside a text, each language has its wording and what is known of it.
- <!-- text.blanks -->The marked pieces, such as a date or an amount, are filled in by the program. All of them have to be there.
- <!-- text.question -->If a reviewer does not understand the original, their question appears at the top. It is answered by changing the original or by whoever looks after it.

### Review a language

<!-- words.review-link -->Each reviewer has a tab for their language. <!-- words-review.one -->It shows one text at a time beside its original, and how many are left. The emergency texts come first, and then what is out of date.

## What you can do

| On the screen | What happens | Who may | Can it be undone? |
|---|---|---|---|
| **Add**, or press a word to remove it <!-- concept-words.edit --> | Changes the words of a language on the page. <!-- concept-words.check -->You see at once what the assistant will read of them. | Whoever may write there | Yes, **Leave them as they were** |
| **Save in a draft** | Keeps it in your draft. Customers get it when somebody signs it. | Whoever may write there | Yes, discard the draft |
| **Change it**, **Change the original** <!-- text.change --> | Opens the text to write another one. | Whoever may write there | Yes, before you save it |
| **Well said** <!-- text.well --><!-- words-review.well --> | Says that a native speaker has read it and it is right. | A reviewer of that language | No |
| **I would say it like this** <!-- words-review.say --> | Opens the text for you to write it better, in a draft. | A reviewer of that language | Yes, discard the draft |
| **I do not understand the original** <!-- words-review.ask --> | Write what is not clear and press **Send the question**: the department that looks after the original gets it. | A reviewer of that language | No |
| **Leave it for later** <!-- words-review.later --> | Goes to the next one. This one goes on waiting. **Previous** goes back to the one before. At the end, **See those that are left** shows them again. | A reviewer of that language | Nothing changes |
| **Versions** <!-- text.versions --> | Opens the history of that text. | Everybody | Nothing changes |

## States and messages

<!-- texts.states -->

| State of a text | What it means |
|---|---|
| The original | It is in English, and the others say the same. |
| Written by an AI, nobody has reviewed it | It is used, but no native speaker has read it. |
| The original has changed | It may say something old. It is used until somebody reviews it. |
| Reviewed | A reviewer of the language says that it is right. |
| Not reviewed by a native speaker | A person signed it, but does not review that language. |

| What you read | What to do |
|---|---|
| Another concept already uses this word <!-- concept-words.used --> | It may confuse the assistant. Think whether both need it. |
| “Put … where it goes” | A piece that the program fills in is missing. Press the button to put it. |
| “It says now: …” | Somebody changed it before you. Your text is still there: copy it and open the page again. |

## What happens next

The draft goes to a signature like any other change. When an original changes, its translations are left as “The original has changed” until somebody reviews each one.

## Common questions

### Should I write misspelled words?

Yes, if customers write them like that. They are only read by the assistant, except the first one.

### Why is a text used if nobody has reviewed it?

Because the alternative is to say nothing in that language. The page shows how many wait, so that you can begin with the important ones.

## For whoever maintains it

- The texts are in `languages.yaml`. `assistant/texts.py` gives each one an address, such as `approved_texts.emergency.fr`.
- `desk/languages.py` says where customers meet each text, who looks after it and how risky it is. A new text needs its line there.
- `knowledge/model.yaml` has the blanks that each text needs. The check refuses one that loses them.
- What a reviewer says is kept with the exact wording of the text and of its original. If one changes, it no longer counts.
