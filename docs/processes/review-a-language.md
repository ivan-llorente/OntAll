---
title: Review the texts of a language
summary: How a native speaker checks the fixed texts that customers read.
also: [translation, native speaker, language reviewer, fixed texts, words]
code: [desk/languages.py, desk/words.py, "web/app/(staff)/words/review/[language]/page.tsx"]
tests: [tests/test_words.py]
---
## In short

The assistant answers in the language of the customer. But some texts are fixed: code says them word for word, and they were translated beforehand. A person who speaks the language reads them one by one. They say that they are right, write them better, or ask what the original means.

## When it begins

- A language has texts that an AI wrote and nobody has read.
- An original changed, and its translations may say something old.
- A new language was added.

## The way

| Step | Who | Where | Do customers notice? |
|---|---|---|---|
| 1. Read the next text | A reviewer of the language | Words and texts, the review of that language | No |
| 2. Say that it is right, or write another | The same person | The same page | No |
| 3. Sign the changes | Another person | The review | **Yes, when it is signed** |

## Step by step

### 1. Read the next text
Open the language in [Words and texts](../screens/words.md) and begin its review. You see the original, the translation and where customers read it.
### 2. Decide
| Button | What happens |
|---|---|
| **Well said** | It is noted that a native speaker has read it. Nothing is published. |
| **I would say it like this** | You write it better, in a draft. |
| **I do not understand the original** | The department that looks after it gets your question. |
| **Leave it for later** | It goes on waiting. |

What is between brackets is filled in by the program. Leave it where it makes sense in your language.
### 3. Sign the changes
What you wrote again goes in one draft. Ask for its signature, as in [any change](change-an-answer.md).

## Where it can turn off

| What happens | What to do |
|---|---|
| Nobody reviews the language. | The text can be published, with a mark that says that no native speaker has read it. |
| A piece between brackets is missing. | The page does not let you save it, and offers to put it back. |
| Somebody changed it before you. | Copy your text, open the page again and compare. |
| The original is what is wrong. | Ask its department. If it changes, all the languages wait for a review again. |

## How it ends

The language has nothing left to read. Its page says how many texts a native speaker has reviewed.

## Time limits

| What | How long |
|---|---|
| To review | None. The text is used meanwhile, with its mark |
| To sign what changed | The same as [any change](change-an-answer.md) |

## For whoever maintains it

- The fixed texts are in `languages.yaml` of each company, and in the database once they are loaded.
- Each translation keeps a fingerprint of the original from which it comes. If it does not match, it says “The original has changed”.
- `desk/languages.py` says who reviews each language. `desk/words.py` keeps the drafts of words and texts.
