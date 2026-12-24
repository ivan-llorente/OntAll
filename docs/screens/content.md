---
title: Content
summary: Everything the assistant can say, by department and topic, with where to read it, change it or stop it.
also: [article, topic, answer, piece, card, search, stop, resume, review date, expired, suggestion, emergency]
pages: [content]
calls: [desk/content_tree, desk/content_topic, desk/content_article, desk/content_card, desk/content_search, desk/stop_list, desk/stop_preview, desk/stop_now, desk/stop_reason, desk/stop_take, desk/stop_resume, desk/stop_temporary, desk/stop_versions, desk/stop_restore, desk/stop_sign, desk/stop_withdraw, desk/expiry_get, desk/expiry_undated, desk/expiry_keep, desk/expiry_seen, desk/suggestion_list, desk/suggestion_topic, desk/suggestion_set, desk/draft_open, desk/review_history]
permissions: [owner, on_call]
tables: [stop, stop_request, stop_told, review_date, review_notice, suggestion, suggestion_run]
code: ["web/app/(staff)/content/[[...piece]]/page.tsx", "web/app/(staff)/content/[[...piece]]/left.tsx", "web/app/(staff)/content/[[...piece]]/piece.tsx", "web/app/(staff)/content/[[...piece]]/undated.tsx", "web/app/(staff)/content/[[...piece]]/shared.tsx", web/parts/stopping.tsx, web/parts/dates.tsx, web/parts/suggested.tsx, desk/content.py, desk/stopping.py, desk/expiry.py, desk/suggestions.py, desk/suggesting.py]
tests: [tests/test_content.py, tests/test_stopping.py, tests/test_expiry.py, tests/test_suggestions.py]
---
## In short

Here is all that the assistant knows, as customers get it now: topics, articles and the pieces behind them. You read it with its source and with what each country says. From here you begin a change, say that a text is still correct, or stop something at once.

## Who can open it

Everybody who works in the company can read all of it, without asking. Drafts are never here. Whoever has no permission does not see how it is made either: the links to drafts, versions and phrases, the suggestions, the review dates and the published changes. Of what is stopped they see that it is, but not why. The buttons to change, to date and to stop appear only for whoever may do it.

## What you see

### At the side

- <!-- content.search -->**Search the content**. Write some words and press **Search**. You can limit it by country and department. The words found are marked, also in the text of one country.
- <!-- content.kinds -->**Show**: topics and articles, or another kind of piece, such as a policy, an action or a product.
- <!-- content.tree -->The departments with their topics, some at a time, with **Previous** and **Next**.

### The first page

- <!-- content.counts -->How many articles, topics, departments and countries there are.
- <!-- content.stopped -->What is stopped now, if anything is.
- <!-- content.links -->Links to **See how it is found**, **Drafts**, **Without a review date** and **Write a new one**.
- <!-- content.suggested -->**The system suggests**: up to five improvements. Code finds them by counting words. No model takes part, so it costs nothing.

### A topic

- <!-- topic.description -->Its description. The assistant reads it to decide which topic to open.
- <!-- topic.articles -->Its articles, with their countries and what can be improved in each one. **Show more** brings the next ones.
- <!-- topic.review -->Its next review.
- <!-- topic.assistant -->**What the assistant sees**: the exact text that the model gets, in the country that you choose. The links of the page go on with that country.
- <!-- topic.see-more -->**What else opens with it**: the products, reasons, policies and actions that come with the topic.
- <!-- topic.changes -->**Published changes**, with who wrote and signed each one.
- <!-- topic.from-concept -->If nobody has written the topic, a mark says that it was made from a concept.

### An article

- <!-- article.answer -->The answer, and other ways to ask the same.
- <!-- article.countries -->**By country**: the same answer, its own, or it does not exist there.
- <!-- article.sources -->Its source and its last review. <!-- article.review -->Then its next review.

### Any other piece

- <!-- piece.fields -->**What it says**, in words, with links to what it uses.
- <!-- piece.internal -->The mark “Internal: customers never see it”, on a whole piece or on one part.
- <!-- piece.countries -->What changes in each country.

## What you can do

### Change it

| On the screen | What happens | Who may | Can it be undone? |
|---|---|---|---|
| **Change** <!-- topic.actions --><!-- article.actions --> | Opens your draft of that piece, or a new one. Customers notice nothing. | Whoever may propose changes there | Yes, discard the draft |
| **Write a new article here** | Opens an empty article of that topic. | Whoever may propose articles there | Yes, discard the draft |
| **Versions** | Opens [its history](versions.md). | Whoever has a permission | Nothing changes |
| **See how it is found** | Opens [the phrases of the topic](finding.md). | Whoever has a permission | Nothing changes |
| **Open its editor** <!-- piece.editor --> | Opens the editor of the policy or of the action. | Whoever has a permission | Nothing changes |

### Say that it is still correct

| On the screen | What happens | Who may | Can it be undone? |
|---|---|---|---|
| **Still correct** <!-- dates.still-correct --> | Asks what you checked it against and the next date. The text stays as it is and nothing is published. | Whoever signs that piece | Give it another date |
| **It is still correct** | Saves the date and what you wrote. | The same | Give it another date |
| **Without a review date** <!-- undated.list --> | Opens the list of what has no date, by department and topic. | Whoever has a permission can read it | Nothing changes |
| Tick the pieces <!-- undated.choose --> | Chooses several, or all of a group. | Whoever signs them | Yes |
| “Still correct” for all of them <!-- undated.save --> | Gives them the same date at once. | Whoever signs them | Give them another date |
| **Change it** | Opens a draft of the piece, from the lists of dates. | Whoever may propose there | Yes, discard the draft |
| **I have seen it** | Takes the notice of a coming date out of your inbox. The date stays. | Whoever was told | No |

- <!-- dates.not-same -->Whoever signed it the last time cannot say again that it is correct. Another pair of eyes looks at it.
- <!-- undated.crowded -->If more than 5<!-- = desk.expiry.CROWD --> articles of a topic would expire on the same day, a warning asks you to think of different days.
- <!-- undated.who -->If you cannot do it, the page says who can.

### Stop something at once

| On the screen | What happens | Who may | Can it be undone? |
|---|---|---|---|
| **Stop now** <!-- stop.now --><!-- topic.stop --><!-- piece.stop --> | Opens a panel. One person is enough, and the reason can wait. | The owner, the reviewer of the country, Risk, or whoever is on call | Nothing is stopped yet |
| “Stop in” the countries chosen <!-- stop.countries --> | The chat stops using it there at once. Customers notice it. | The same | Another person has to sign to resume it |
| **I will look at it** <!-- stop.look --> | Says to the others that you take care of it. | The owner, the reviewer of the country or Risk | No |
| **Write the reason**, **Change the reason**, **Save the reason** <!-- stop.reason --> | Keeps why it was stopped. | Whoever stopped it, or may look after it | Yes, change it |
| **Resume as it was**, **Ask to resume it** <!-- stop.resume --> | Asks for a signature to use it again as it was. | The owner, the reviewer of the country or Risk | Withdraw the request |
| **Say another text for 24 hours**, **Ask for its signature** <!-- stop.temporary --> | Asks for a signature for a short text, of up to 300 letters. The model translates it, and that costs money. | The same | Withdraw the request |
| **Emergency restore**, **Restore** <!-- stop.restore --> | Asks to publish at once an earlier version that somebody signed. | The owner or Risk. Not for actions | Withdraw the request |
| **Sign: resume it**, **Sign the text**, **Sign: publish it now** <!-- stop.sign --> | Signs what was asked, and customers notice it at once. | Whoever may sign it and did not ask for it | Stop it again |
| **Reject**, **Reject it** | Asks why, and it goes on stopped. | The same | They can ask again |
| **Withdraw it** | Takes your request back. | Whoever asked | Yes, ask again |

The panel of **Stop now** also says:

- <!-- stop.says -->What the chat will say meanwhile, in the languages of the customers.
- <!-- stop.until -->Until when: another version is published, or a time. When the time comes you are told. It does not come back by itself.
- <!-- stop.actions -->For an action, how many changes were not confirmed and will not run, how many were already sent and will be checked, and which team gets the customers.

### Answer a suggestion

| On the screen | What happens | Who may | Can it be undone? |
|---|---|---|---|
| **Make it easier to find**, **Split it**, **Clarify the descriptions**, **Edit**, **Join them** <!-- content.suggested-act --> | Opens a draft ready for that improvement. | Whoever may change the piece | Yes, discard the draft |
| **Keep both and warn me if they stop matching** | Links two articles. If a change makes their figures different, whoever signs sees it. | Whoever may change one of them | Yes, in the [topic map](topics.md) |
| **Not now**, **It is fine as it is** <!-- content.suggested-aside --> | Sets the suggestion aside. With the second one you may write why, and you press **It is fine**. It comes back if the piece changes. | Whoever may change the piece | Yes, **Undo** |

## States and messages

| What you read | What it means |
|---|---|
| “There is a newer version. Reload.” <!-- content.newer --> | Something was published while you were reading. Press **Reload**. |
| Review before a day <!-- dates.state --> | It has a date and there is time. |
| **Overdue** | The date has passed. The page says whether the chat still uses it. |
| “Without a review date” | Nothing makes it expire. |
| “Not used now” <!-- stop.expired --> | Its review date passed, so the chat stopped using it by itself. |
| “Does this version solve it?” <!-- stop.solved --> | In a [review](reviews.md) of something stopped. If you say yes, the stop ends when it is published. |
| “Nobody can sign it now.” | Ask whoever administers access for another person. |

## What happens next

A change goes through a test and a signature: see [Change what customers read](../processes/change-an-answer.md). Something stopped stays stopped until another person signs, or until a version that solves it is published.

## Common questions

### What does a customer hear when an article is stopped?

The text prepared for it, or a general one that says that it cannot be confirmed now. Then a person takes the conversation.

### Why does it need another person to resume, and only one to stop?

A stop by mistake does little harm. To resume something wrong could do a lot.

### Why can I not see a country in the search?

The search shows the common text and the text of each country that has its own. If a country says the same, it does not appear apart.

## For whoever maintains it

- `desk/content.py` reads the active release. The page remembers the first one that it saw, to say when there is another.
- “What the assistant sees” calls the same function as the assistant, so it is never an imitation.
- `SIGNER` in `desk/stopping.py` says who signs what ends a stop. `LATE` is the time after which the deputies are told that nobody takes care.
- `LEAST` in `desk/suggesting.py` has how much something has to weigh to be suggested.
- An expired piece is a row of `stop` by `expired`, so the chat has one way to leave something out.
