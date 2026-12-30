---
title: Calls to the server
summary: Every call that the web makes to the server, what it does and where it is explained.
also: [api, endpoints, rest, http, requests, post]
---
## How to read it

All of them are `POST /api/` and the name, with JSON. The server only answers to the same computer.

- Those that begin with `chat/` are the only ones that a customer can make.
- Those that begin with `desk/` say who asks, in the header `X-Person`. The server looks at their permissions in each one.
- A mistake of whoever asks is a 400, without permission a 403, not there a 404, and something that changed meanwhile a 409.

## The list

### From the customer's chat

| Call | What it does | Explained in |
|---|---|---|
| `chat/open` | What the page needs before anybody writes. Without a customer, those there are to choose from: the sign-in is simulated. | [The customer's chat](../screens/chat.md) |
| `chat/start` | Begins a conversation of a customer, a visitor or a representative. | [The customer's chat](../screens/chat.md) |
| `chat/message` | A message of the customer. | [The customer's chat](../screens/chat.md) |
| `chat/answer` | The answer to a card, such as a confirmation. | [The customer's chat](../screens/chat.md) |
| `chat/simpler` | Says the last reply again in easier words. | [The customer's chat](../screens/chat.md) |
| `chat/news` | What there is since the last time: how a change that nobody confirmed ended, and what the person who has the case has written or prepared. The page asks while something is being checked or somebody has the case. | [The customer's chat](../screens/chat.md) |
| `chat/prepared` | The customer answers to an action that a person has prepared. No model takes part. | [The customer's chat](../screens/chat.md) |
| `chat/person` | Passes the conversation to a person, or asks which team. It works while the assistant answers, and without a model. | [The customer's chat](../screens/chat.md) |
| `chat/country` | A visitor chooses the country, or another one. | [The customer's chat](../screens/chat.md) |
| `chat/send` | The customer sends a request to a person, as they see it, or says in which language they want to go on. | [Test bench](../screens/bench.md), [The customer's chat](../screens/chat.md) |
| `chat/complaint` | What is proposed for a complaint, for the customer to write it as they want. | [The customer's chat](../screens/chat.md) |
| `chat/complain` | The complaint, letter for letter. If something in it had to be hidden, nothing is sent: they see how it would be, and send it again. | [The customer's chat](../screens/chat.md) |
| `chat/complaint_reply` | The customer answers what the desk has asked about one of their complaints. No model takes part. | [The customer's chat](../screens/chat.md) |
| `chat/urgent` | Theft or fraud, from somebody who is not identified: what happened and where to call them. It works without a model. | [The customer's chat](../screens/chat.md) |
| `chat/contact` | Where to call whoever is not identified, for a case that they already have. | [The customer's chat](../screens/chat.md) |
| `chat/report` | Somebody says that a reply is not right. The page says which one: what it used is read here. | [The customer's chat](../screens/chat.md) |

### From the test pages and the start

| Call | What it does | Explained in |
|---|---|---|
| `info` | The companies, their customers and the model that is set, for the test bench. | [Test bench](../screens/bench.md), [Home](../screens/home.md) |
| `customer` | The data of an invented customer, as they are now. | [Test bench](../screens/bench.md) |
| `start` | Begins a conversation in the test bench. | [Test bench](../screens/bench.md) |
| `message` | A message of the test bench. | [Test bench](../screens/bench.md) |
| `answer` | The answer to a question that was waiting, in the test bench. | [Test bench](../screens/bench.md) |
| `news` | What has happened in a conversation of the test bench since the last time. | [Test bench](../screens/bench.md) |
| `reset` | Puts the data of the invented customers as they were at the beginning. | [Test bench](../screens/bench.md) |
| `tests` | The experiments that there are, and what can be run. | [Experiments](../screens/experiments.md) |
| `test_run` | Runs some tests with the real model. | [Experiments](../screens/experiments.md) |
| `test_stop` | Stops the tests that are running. | [Experiments](../screens/experiments.md) |
| `test_report` | The result of an experiment. | [Experiments](../screens/experiments.md) |
| `desk/companies` | The companies that are loaded. | [Home](../screens/home.md) |
| `desk/sign_in` | The people who can be chosen, and the menu until somebody is. | [Home](../screens/home.md) |

### `desk/access.py`

| Call | What it does | Explained in |
|---|---|---|
| `desk/access_list` | Everybody with what they may do, what waits for an answer and what has to be solved. For whoever is responsible for somebody, only theirs. | [Access](../screens/access.md) |
| `desk/access_get` | One person: their permissions with where each one comes from, its dates and its use, those that ended, and their record. | [Access](../screens/access.md) |
| `desk/access_preview` | What saving it would let them do, or what stops it. It saves nothing. | [Access](../screens/access.md) |
| `desk/access_give` | Asks for a new permission. It does not count until whoever is responsible for that person accepts it. | [Access](../screens/access.md) |
| `desk/access_cover` | Asks for somebody to sign in the place of a person who is away, who keeps theirs. When it ends, it ends by itself. | [Access](../screens/access.md) |
| `desk/access_reduce` | Asks to leave a permission with fewer places or days. | [Access](../screens/access.md) |
| `desk/access_remove` | Asks to take a permission away. | [Access](../screens/access.md) |
| `desk/access_suspend` | At once, and nobody has to accept it. What they could sign is asked of others, and what they signed and is not published yet does not count any more. | [Access](../screens/access.md) |
| `desk/access_resume` | Asks to let in again somebody who was suspended, or to use again a permission that a review suspended. | [Access](../screens/access.md) |
| `desk/access_move` | Asks to change the department of somebody, or to leave them in none. Its roles say what reaches them, so whoever is responsible for them has to accept it. | [Access](../screens/access.md) |
| `desk/access_answer` | Accepts or refuses what was asked for. Accepted, it counts at once. | [Access](../screens/access.md) |
| `desk/access_withdraw` | Whoever gives access takes back something that was asked for. | [Access](../screens/access.md) |
| `desk/access_begin_review` | Each responsible person gets the list of their people. No answer comes chosen beforehand. | [Access](../screens/access.md) |
| `desk/access_review` | The answer about one permission: keep it, reduce it or remove it. It counts at once. | [Access](../screens/access.md) |
| `desk/access_record` | What was done with the permissions, by whom and why. | [Access](../screens/access.md) |

### `desk/api.py`

| Call | What it does | Explained in |
|---|---|---|
| `desk/me` | The person of the header and their menu. | [Profile](../screens/profile.md) |
| `desk/screen` | Whether the page of an address may be opened. person: it depends on who they are, so without one it cannot be shown yet. | [Home](../screens/home.md) |
| `desk/home` | What the person can do, and the last things in the record that they did or that were done to them. | [Profile](../screens/profile.md) |

### `desk/autonomy.py`

| Call | What it does | Explained in |
|---|---|---|
| `desk/autonomy_list` | Every action in every country, what exceeds its criteria and the plans that wait for a signature. | [Autonomy](../screens/autonomy.md) |
| `desk/autonomy_get` | One action in one country: where it is, whether it can move on, the way back, its plans and what was done. | [Autonomy](../screens/autonomy.md) |
| `desk/autonomy_propose` | Asks for a plan to be signed. Until then, and also after it, customers get the same: what is signed is the way, and moving along it is done by a person. | [Autonomy](../screens/autonomy.md) |
| `desk/autonomy_sign` | Another person decides on a plan. Never whoever wrote it. | [Autonomy](../screens/autonomy.md) |
| `desk/autonomy_withdraw` | Takes back a plan that waits for its signature. | [Autonomy](../screens/autonomy.md) |
| `desk/autonomy_move` | To the next phase of its plan, and only to that one, if everything that the plan asks for is met now. The page may be from some minutes ago, so all of it is looked at again. | [Autonomy](../screens/autonomy.md) |
| `desk/autonomy_back` | To any step before, at once and without anybody's permission. If its plan has that phase, it goes on from there; if not, it needs another plan to grow again. | [Autonomy](../screens/autonomy.md) |
| `desk/autonomy_reason` | Why it is where it is, when there is time to write it. | [Autonomy](../screens/autonomy.md) |

### `desk/backends.py`

| Call | What it does | Explained in |
|---|---|---|
| `desk/backends_list` | The services that publish their artifacts, with the version that each one runs and the one whose cards count. | [Backend services](../screens/backends.md) |
| `desk/backends_get` | A version of a service: its cards with what proves each one, the questions, who sees what, and what it touches of what was signed. | [Backend services](../screens/backends.md) |
| `desk/backends_save` | Answers what the service does not say, and opens or closes each piece to a product. Whoever does it does not sign it. | [Backend services](../screens/backends.md) |
| `desk/backends_sign` | The cards of a version count from now on in OntAll Flows. Who signs is responsible for the department, and has not answered or opened anything in it. | [Backend services](../screens/backends.md) |
| `desk/backends_arrive` | Only in the simulation: the service publishes its next version, and it is the one that runs from now on. | [Backend services](../screens/backends.md) |

### `desk/cases.py`

| Call | What it does | Explained in |
|---|---|---|
| `desk/case_list` | The open cases of their teams and countries, the urgent ones first. Of the others, only how many there are. | [Cases](../screens/cases.md) |
| `desk/case_get` | All that there is to know of a case. before: what the page had read, to point out what has changed. | [Cases](../screens/cases.md) |
| `desk/case_take` | Only one person can take it, and it can be only taken if nobody has it. | [Cases](../screens/cases.md) |
| `desk/case_moved_seen` | Somebody has seen that a case was moved. | [Cases](../screens/cases.md) |
| `desk/case_keep` | What is being written, for it not to be lost if the case is given to somebody else. It is not sent. | [Cases](../screens/cases.md) |
| `desk/case_prepare` | Sends the card of an action to the customer or, with phone, carries out what they have confirmed by telephone. The gate decides with the data of this moment, whatever the page had. | [Cases](../screens/cases.md) |
| `desk/case_close` | Solved, passed to another team or waiting for the customer, with a sentence of what was agreed. | [Cases](../screens/cases.md) |
| `desk/case_report` | What a human agent finds wrong in a piece. It changes nothing for customers: whoever is in charge of it looks at it. | [Cases](../screens/cases.md) |

### `desk/clashes.py`

| Call | What it does | Explained in |
|---|---|---|
| `desk/clash_list` | The contradictions of a topic. | [Sources](../screens/sources.md), [Two documents do not agree](../processes/documents-that-disagree.md) |
| `desk/clash_settle` | Which one is right. It is written in every piece that says it, and it can be changed until one of them is signed. | [Sources](../screens/sources.md) |
| `desk/clash_ask` | They do not know: whoever looks at contradictions there is asked. The pieces that say it wait. | [Sources](../screens/sources.md) |
| `desk/clash_apart` | Takes to another draft the pieces that wait for an answer, so that the rest can go on. | [Sources](../screens/sources.md) |

### `desk/complaints.py`

| Call | What it does | Explained in |
|---|---|---|
| `desk/complaint_list` | The complaints of their teams and countries by deadline, and the answers that they have to read as language reviewers. | [Complaints](../screens/complaints.md) |
| `desk/complaint_get` | All that there is to know of a complaint. case is the same as in Cases. before: what the page had read. | [Complaints](../screens/complaints.md) |
| `desk/complaint_take` | A person takes a complaint. | [Complaints](../screens/complaints.md) |
| `desk/complaint_note` | Adds a note to a complaint. The customer does not see it. | [Complaints](../screens/complaints.md) |
| `desk/complaint_translate` | What the customer says, in the language of whoever looks into it. It goes beside their words, which stay as they are. | [Complaints](../screens/complaints.md) |
| `desk/complaint_decide` | Who is right, why and what is done about it. It can be changed until the answer is sent. | [Complaints](../screens/complaints.md) |
| `desk/complaint_see` | The whole answer, as the customer will read it. Nothing is sent. | [Complaints](../screens/complaints.md) |
| `desk/complaint_ask_reading` | Asks the language reviewers to read the answer, because nobody of the team speaks its language. | [Complaints](../screens/complaints.md) |
| `desk/complaint_answer` | Sends the answer, once the person has seen it whole and confirms it. next: where to go next, as they saw it: code writes it, and it goes with every answer. | [Complaints](../screens/complaints.md) |
| `desk/complaint_close` | Once it is answered and nothing else has to be done. Only a person closes it: time never does. | [Complaints](../screens/complaints.md) |
| `desk/complaint_read` | It reads well, or it has to change and why. The text is not theirs to change. | [Complaints](../screens/complaints.md) |

### `desk/content.py`

| Call | What it does | Explained in |
|---|---|---|
| `desk/content_tree` | The departments and their topics. | [Content](../screens/content.md) |
| `desk/content_topic` | A topic with its articles. | [Content](../screens/content.md) |
| `desk/content_article` | An article, as the customers of a country get it. | [Content](../screens/content.md) |
| `desk/content_card` | A piece of any other kind. | [Content](../screens/content.md) |
| `desk/content_search` | Looks for words in the published content. | [Content](../screens/content.md) |
| `desk/source_list` | The documents that this person may read. | [Sources](../screens/sources.md) |
| `desk/source_form` | What the form to add a document needs. | [Sources](../screens/sources.md) |
| `desk/source_get` | A document with its passages. | [Sources](../screens/sources.md) |

### `desk/conversations.py`

| Call | What it does | Explained in |
|---|---|---|
| `desk/trace_list` | The conversations that this person may read, the last one first. Nobody is looked for by their name: the reference is the number of the case. | [Conversations](../screens/conversations.md) |
| `desk/trace_get` | The trace, for this person. | [Conversations](../screens/conversations.md) |
| `desk/trace_reveal` | Opens one datum, for this person and for some minutes. It needs a reason and a case, and stays in their name. | [Conversations](../screens/conversations.md) |
| `desk/trace_hide` | Something that code left in view and should not be. From now on it is hidden in this conversation, for everybody who reads it masked. | [Conversations](../screens/conversations.md) |
| `desk/trace_remark` | A note beside the trace. With finding, of independent control: it goes to whoever is in charge, and changes nothing. | [Conversations](../screens/conversations.md), [Versions](../screens/versions.md) |
| `desk/trace_draft` | A draft with a piece of the conversation, which remembers the turn where it began. | [Conversations](../screens/conversations.md) |
| `desk/trace_export` | A file with what is needed to rebuild a decision, always masked, with its date and its fingerprint: {name, text, fingerprint}. It is noted. | [Conversations](../screens/conversations.md), [Versions](../screens/versions.md) |
| `desk/trace_accesses` | Who has seen what, for independent control. | [Conversations](../screens/conversations.md) |

### `desk/correcting.py`

| Call | What it does | Explained in |
|---|---|---|
| `desk/test_list` | All the tests, those that wait and those that were withdrawn. Of the reserved ones, whoever may not read them only gets how many there are. | [Tests](../screens/tests.md) |
| `desk/test_get` | The page of a test or, with new, what a new question begins with. | [Tests](../screens/tests.md) |
| `desk/test_try` | What the new form accepts and refuses. Nothing is saved. A question that is not written yet has no saved replies. | [Tests](../screens/tests.md) |
| `desk/test_save` | Saves a correction. It counts at once if whoever writes it may do it alone; if not, it waits until somebody else accepts it. | [Tests](../screens/tests.md) |
| `desk/test_propose` | Asks the model for the form. The person sees it, tries it and saves it or not: from then on it is theirs. | [Tests](../screens/tests.md) |
| `desk/test_retire` | A question that is ambiguous does not run any more. Its results stay in the experiments where it ran. | [Tests](../screens/tests.md) |
| `desk/test_new` | Writes a question. It runs once somebody else has accepted it. | [Tests](../screens/tests.md) |
| `desk/test_sign` | Accepts or refuses what somebody else wrote, or takes back one's own. | [Tests](../screens/tests.md) |

### `desk/disagreements.py`

| Call | What it does | Explained in |
|---|---|---|
| `desk/disagree_look` | The page has left a field of an article. If the company wants the AI to look, it looks. The text is saved before, and it does not wait for this. | [Something else is already said](../mechanisms/disagreements.md) |
| `desk/disagree_answer` | What to do with two sentences that do not agree. version, without sure, only says what would not be said any more. | [Something else is already said](../mechanisms/disagreements.md) |
| `desk/disagree_back` | The two articles as they were before one became the new version of the other. | [Something else is already said](../mechanisms/disagreements.md) |
| `desk/disagree_reply` | What the owner of the other piece says. It is for whoever writes: it changes no text, so it does not make them an author, and they can still sign. | [Something else is already said](../mechanisms/disagreements.md) |

### `desk/drafts.py`

| Call | What it does | Explained in |
|---|---|---|
| `desk/draft_open` | The person's open draft with this piece, or a new one. | [Content](../screens/content.md) |
| `desk/draft_new` | An article in a topic, a topic in a department, or who looks at an incident of a department: in a draft of its own, or in the one that the page has open. | [Drafts](../screens/drafts.md) |
| `desk/draft_get` | The draft and one of its pieces: the one of page, or the one it was opened for. edit: also to change it while it waits for a signature. | [Drafts](../screens/drafts.md) |
| `desk/draft_put` | Saves a piece in a draft. | [Drafts](../screens/drafts.md) |
| `desk/draft_undo` | Gives back a field, or the whole piece, as it was when the edit began. | [Drafts](../screens/drafts.md) |
| `desk/draft_remove` | Removes an article or a topic. If something names it, it says what, and does it only when the page insists with sure. | [Drafts](../screens/drafts.md) |
| `desk/draft_settle` | The published piece changed after the edit began: keep says what stays, "mine" (each field that the draft changed, on the new one) or "published". | [Drafts](../screens/drafts.md) |
| `desk/draft_discard` | Ends a draft, with everything in it. | [Drafts](../screens/drafts.md) |
| `desk/draft_list` | Those that somebody is working on, the last changed first. One where nothing has been changed is not shown. | [Drafts](../screens/drafts.md) |

### `desk/excepting.py`

| Call | What it does | Explained in |
|---|---|---|
| `desk/exception_ask` | Whoever has the case asks for an exception, with the reason. | [Cases](../screens/cases.md) |
| `desk/exception_decide` | Authorises a request, refuses it or asks for another amount. Whoever asked never decides. | [The shift](../screens/shift.md) |

### `desk/expiry.py`

| Call | What it does | Explained in |
|---|---|---|
| `desk/expiry_get` | The dates of one piece. | [Content](../screens/content.md) |
| `desk/expiry_undated` | The pieces without a review date, by department and topic, to give them one. With topic or kind, those of one of them. | [Content](../screens/content.md) |
| `desk/expiry_keep` | The text stays, with another date. One signature, that is not that of whoever signed it last time. It makes no version and no release, and it ends the stop if it had expired. | [Content](../screens/content.md) |
| `desk/expiry_seen` | They have looked at some notices. | [Content](../screens/content.md) |

### `desk/extracting.py`

| Call | What it does | Explained in |
|---|---|---|
| `desk/extract_plan` | How many passages there are to read and to write with, and about how much it costs, before anybody presses the button. | [Sources](../screens/sources.md) |
| `desk/extract_start` | Begins to turn documents into pieces. It calls the model. | [Sources](../screens/sources.md) |
| `desk/extract_state` | The run that is going on in this company or, if there is none, the last one. | [Sources](../screens/sources.md) |
| `desk/extract_stop` | Stops turning documents into pieces. What is done is kept. | [Sources](../screens/sources.md) |

### `desk/failing.py`

| Call | What it does | Explained in |
|---|---|---|
| `desk/failure_get` | A failure, with what is known of it and what can be done. | [Experiments](../screens/experiments.md) |
| `desk/failure_answer` | Whether the reply that does not pass is correct for the customer. ask: they do not know, and somebody who reads the language is asked. | [Experiments](../screens/experiments.md) |
| `desk/failure_cause` | Where a person thinks that it broke. It goes to whoever can correct it. | [Experiments](../screens/experiments.md) |
| `desk/failure_probe` | Checks the saved replies with the test as it is now, which is free, or asks the model again in other conditions. | [Experiments](../screens/experiments.md) |
| `desk/failure_stop` | Stops a check of a failure. | [Experiments](../screens/experiments.md) |
| `desk/failure_return` | It is not theirs. It goes back to Quality with the reason. | [Experiments](../screens/experiments.md) |
| `desk/failure_close` | Closed by hand. If the question fails again, another failure is opened. | [Experiments](../screens/experiments.md) |
| `desk/failure_draft` | Opens a draft with the piece that the cause points to or, with seen, the one where code sees that it broke. What the failure is about goes with it. | [Experiments](../screens/experiments.md) |

### `desk/finding.py`

| Call | What it does | Explained in |
|---|---|---|
| `desk/finding_table` | How well each topic is found in the content asked for, from worst to best. | [How topics are found](../screens/finding.md) |
| `desk/finding_topic` | A topic with its phrases, those that fail first, and what the assistant has in front when it chooses. | [How topics are found](../screens/finding.md) |
| `desk/finding_run` | Asks the real model with every kept phrase of a department, of a topic or of the company. | [How topics are found](../screens/finding.md) |
| `desk/finding_stop` | Stops the test of how topics are found. | [How topics are found](../screens/finding.md) |
| `desk/phrase_add` | What a person writes, one phrase on each line. They count from now on. | [How topics are found](../screens/finding.md) |
| `desk/phrase_set` | Keeps, corrects or removes a phrase. was is what the page showed: if it is not that any more, nothing changes. | [How topics are found](../screens/finding.md) |
| `desk/phrase_suggest` | Asks the model for phrases. They wait until a person keeps them. | [How topics are found](../screens/finding.md) |

### `desk/flows.py`

| Call | What it does | Explained in |
|---|---|---|
| `desk/flows_list` | The flows that this person may start and their cases, with those that wait for them first. A case whose days have passed goes on. | [Flow cases](../screens/flows.md) |
| `desk/flows_get` | A case: what is known, what has happened, what it waits for, and the way that is left, worked out from the cards. | [Flow cases](../screens/flows.md) |
| `desk/flows_cards` | A flow as its cards say it in a country, drawn as a way, and what they leave without a way out: the questions for operations. | [Processes](../screens/processes.md) |
| `desk/flows_start` | Begins a case. In the simulation, whoever may attend them also says what the customer writes or what comes on its date. | [Flow cases](../screens/flows.md) |
| `desk/flows_do` | The step that waits for a person. The gate is asked again now. | [Flow cases](../screens/flows.md) |
| `desk/flows_sign` | The second signature: somebody else says yes or no. | [Flow cases](../screens/flows.md) |
| `desk/flows_prove` | The code that the customer says. In the simulation it is seen among what the systems did. | [Flow cases](../screens/flows.md) |
| `desk/flows_identify` | Whose message it is, when it came from an address that nobody knows. | [Flow cases](../screens/flows.md) |
| `desk/flows_fill` | What the model did not find in the text. | [Flow cases](../screens/flows.md) |
| `desk/flows_answered` | Only in the simulation: whoever was asked answers, or the days pass. | [Flow cases](../screens/flows.md) |
| `desk/flows_again` | Tries once more, after a system that did not answer or a rule that somebody has changed. | [Flow cases](../screens/flows.md) |
| `desk/flows_close` | Ends a case by hand, with what was done outside. | [Flow cases](../screens/flows.md) |

### `desk/full_check.py`

| Call | What it does | Explained in |
|---|---|---|
| `desk/check_start` | Asks the real model all the tests, with the draft and with what is published. | [Drafts](../screens/drafts.md) |
| `desk/check_stop` | Stops the full check of a draft. | [Drafts](../screens/drafts.md) |
| `desk/check_get` | The page of the check. It never calls the model. show: a person who writes and may also read the reserved questions asks to see them, and it is noted. | [Drafts](../screens/drafts.md) |
| `desk/check_reason` | Why a question that gets worse is accepted. Whoever signs reads it. For one that blocks, there is no reason that is enough. | [Drafts](../screens/drafts.md) |
| `desk/hint_save` | What whoever writes gets of a reserved question, in words of Quality. It leaves the draft sent back. If the hint copies the question it warns; with sure it is sent, and the question stops being reserved. | [Drafts](../screens/drafts.md) |
| `desk/item_mark` | Marks a test as critical, with its reason, or as reserved. | [Tests](../screens/tests.md) |
| `desk/critical_agree` | An owner has reviewed the critical questions that the files propose. ids: those that they had in front. | [Tests](../screens/tests.md) |

### `desk/inbox.py`

| Call | What it does | Explained in |
|---|---|---|
| `desk/inbox_list` | The tabs of the inbox. The filters choose rows in all of them; totals are without filters. | [Inbox](../screens/inbox.md) |
| `desk/inbox_draft` | Opens a draft with the piece that a report or a published change is about. | [Inbox](../screens/inbox.md) |
| `desk/inbox_nothing` | Nothing to change, and why. Of a clash, only that they have seen it. | [Inbox](../screens/inbox.md) |

### `desk/overview.py`

| Call | What it does | Explained in |
|---|---|---|
| `desk/overview` | What the home page shows. | [OntAll Assistant](../screens/assistant.md) |

### `desk/policies.py`

| Call | What it does | Explained in |
|---|---|---|
| `desk/policy_list` | All the rules, with what each one checks. | [Policies](../screens/policies.md) |
| `desk/policy_get` | A policy or an action, for its editor. | [Policies](../screens/policies.md) |
| `desk/policy_save` | Puts the three forms in a draft: the one of the page, or a new one. Nothing reaches customers from here. | [Policies](../screens/policies.md) |
| `desk/policy_replay` | What would have happened with the rules of a draft. | [Policies](../screens/policies.md) |
| `desk/policy_wanted` | Says of a decision that changes whether it was meant. | [Policies](../screens/policies.md) |
| `desk/policy_sound` | One call to the model: what the customer would read in each language. Each conversation words it again, so it is a sample. | [Policies](../screens/policies.md) |
| `desk/policy_sounds_right` | A reviewer of a language says that it sounds right. | [Policies](../screens/policies.md) |

### `desk/portal.py`

| Call | What it does | Explained in |
|---|---|---|
| `desk/portal` | The two products, what they share and what waits for the person, for the home page. | [Home](../screens/home.md) |

### `desk/proposing.py`

| Call | What it does | Explained in |
|---|---|---|
| `desk/propose_get` | What can be asked for in a piece of a draft, about how much it costs, and the proposals that wait for an answer. | [Drafts](../screens/drafts.md) |
| `desk/propose` | One call to the model. what: one of the suggested requests, that may also have words of the person in request. Without it, only their words. | [Drafts](../screens/drafts.md) |
| `desk/propose_use` | Puts one of its options in the draft, as if this person had written it. adjust: they are going to go on writing on it. | [Drafts](../screens/drafts.md) |
| `desk/propose_discard` | Forgets a proposal of the AI. | [Drafts](../screens/drafts.md) |

### `desk/publishing.py`

| Call | What it does | Explained in |
|---|---|---|
| `desk/review_seen` | They have looked at a published change. reason: why they leave it as it is, if they say it. | [Review](../screens/reviews.md) |
| `desk/review_history` | The changes of a piece that were published from the console, the last one first. | [Content](../screens/content.md) |

### `desk/quality.py`

| Call | What it does | Explained in |
|---|---|---|
| `desk/quality_list` | The groups that this person sees, the ones with more customers first. | [What to fix](../screens/quality.md) |
| `desk/quality_again` | On request. If nothing has happened since the last time, nothing is counted. | [What to fix](../screens/quality.md) |
| `desk/quality_get` | A group of What to fix, with its conversations. | [What to fix](../screens/quality.md) |
| `desk/quality_set` | It is not a problem, with why; it is already being fixed, with the draft; or it has to be looked at again. | [What to fix](../screens/quality.md) |
| `desk/quality_assign` | Somebody who sees it takes it, or gives it to another one. They find it in their inbox. | [What to fix](../screens/quality.md) |
| `desk/quality_split` | Takes some conversations to a group of their own, because they are about something else. Those that come later go with the ones that they look like. | [What to fix](../screens/quality.md) |
| `desk/quality_draft` | A draft with the piece of the group, which is being fixed from now on. | [What to fix](../screens/quality.md) |
| `desk/quality_propose` | An article that nobody has written: with what customers asked, and a gap where the answer goes. Its owner gets it, to say which source has it. | [What to fix](../screens/quality.md) |
| `desk/quality_solved` | By country and language, with a sample of those that seem to have gone well. | [What to fix](../screens/quality.md) |
| `desk/quality_said` | Whether it is well said in each language: the replies for whoever reviews it, and for Quality what they have said. | [What to fix](../screens/quality.md) |
| `desk/quality_read` | What somebody thinks after reading one of the sample. Each one is read once. | [What to fix](../screens/quality.md) |
| `desk/quality_effect` | What happened with a piece in the 14 days before its version in use and in the 14 days after. | [Versions](../screens/versions.md) |

### `desk/rehearsals.py`

| Call | What it does | Explained in |
|---|---|---|
| `desk/rehearsal_get` | What the panel of a draft shows. | [Invented customers](../mechanisms/invented-customers.md) |
| `desk/rehearsal_start` | Starts a round. itself: the page asks for it when somebody stops writing. sure: it may go over the limit of this draft, and the request that was waiting for it goes on. | [Invented customers](../mechanisms/invented-customers.md) |
| `desk/rehearsal_stop` | Stops the invented customers of a draft. What was done is kept. | [Invented customers](../mechanisms/invented-customers.md) |
| `desk/rehearsal_answer` | What a person says of a customer that did not get the right answer. An empty answer takes back the one that there was. | [Invented customers](../mechanisms/invented-customers.md) |
| `desk/rehearsal_confirm` | The figures and conditions of an article without a source that can be read: somebody has looked at them. | [Invented customers](../mechanisms/invented-customers.md) |
| `desk/rehearsal_reply` | The owner answers. It changes nothing by itself: whoever writes decides. | [Invented customers](../mechanisms/invented-customers.md) |

### `desk/reorganising.py`

| Call | What it does | Explained in |
|---|---|---|
| `desk/organise_get` | All that the page needs to begin: the article, what there is to share out, where it could go and what looks like it. | [Drafts](../screens/drafts.md) |
| `desk/organise_try` | How it would be left, without saving anything. | [Drafts](../screens/drafts.md) |
| `desk/organise_save` | The operation, in the draft: its edits and the step that keeps them together. | [Drafts](../screens/drafts.md) |
| `desk/organise_undo` | Everything that a step did, at once. If something was changed on top, it says what would be lost, and does it only when the page insists with sure. | [Drafts](../screens/drafts.md) |
| `desk/organise_tests` | The tests of a split article that nobody has said which half they belong to. Meanwhile they stay with the first one. | [Drafts](../screens/drafts.md) |
| `desk/organise_belongs` | Somebody says it: tests is {key: "A" or "B"}. | [Drafts](../screens/drafts.md) |
| `desk/organise_divide` | One call to the model, that only says where each question and each sentence would go. Nothing changes in the draft. | [Drafts](../screens/drafts.md) |

### `desk/replying.py`

| Call | What it does | Explained in |
|---|---|---|
| `desk/case_draft` | The AI writes a reply that rests on the numbered pieces of the case. Code drops the references that do not exist, and marks each sentence that has none or that says a figure that they do not have. | [Cases](../screens/cases.md) |
| `desk/case_translate` | The message in the customer's language, and back, to check it. | [Cases](../screens/cases.md) |
| `desk/case_translate_talk` | What was said and is not in the language of whoever has the case. The original stays as it is, with the translation beside it. | [Cases](../screens/cases.md) |
| `desk/case_send` | The person presses the button. translation: the one that they have checked; without it, it goes as they wrote it. In a complaint, it asks the customer for something: the answer is sent from complaints.py. | [Cases](../screens/cases.md) |

### `desk/second.py`

| Call | What it does | Explained in |
|---|---|---|
| `desk/second_ask` | Asks for the second signature of what the customer has confirmed: in the chat, prepared, or by telephone. | [Cases](../screens/cases.md) |
| `desk/second_reply` | Whoever asked gives the proof that they were asked for. The clock goes on from where it was, and whoever signs has to say again what proves it. | [Cases](../screens/cases.md) |
| `desk/second_list` | What waits for their signature. What they may not sign is not here. | [Second signatures](../screens/signatures.md) |
| `desk/second_get` | A request, to be signed. opinion is only there once this person has said what proves it. | [Second signatures](../screens/signatures.md) |
| `desk/second_answer` | What supports it, for this person. Only then do they get the opinion of whoever asks. They may change it until they decide, and the record keeps each one. | [Second signatures](../screens/signatures.md) |
| `desk/second_decide` | Signs it, refuses it or asks for more proof. Signing carries it out. | [Second signatures](../screens/signatures.md) |

### `desk/settings.py`

| Call | What it does | Explained in |
|---|---|---|
| `desk/settings_get` | All the settings with their value in force, what waits and what was changed. | [Settings](../screens/settings.md) |
| `desk/setting_preview` | What the changes chosen would do, and what stops them. It saves nothing. | [Settings](../screens/settings.md) |
| `desk/setting_ask` | Sends the changes, all together, to whoever can sign them. Until then they change nothing. | [Settings](../screens/settings.md) |
| `desk/setting_decide` | Approve or reject, all its changes together. The next one who asks for a setting gets the new value. What deletes data needs sure. | [Settings](../screens/settings.md) |
| `desk/setting_withdraw` | Whoever asked for it takes it back. | [Settings](../screens/settings.md) |

### `desk/settling.py`

| Call | What it does | Explained in |
|---|---|---|
| `desk/topic_queue` | The topics one after another, and how far the first load has gone. When it will end is not said, because nobody knows it. | [Sources](../screens/sources.md) |
| `desk/piece_open` | They have read a piece that the AI wrote. | [Drafts](../screens/drafts.md) |
| `desk/extract_review` | The last draft that the AI wrote of a topic, or how to begin if there is none. What the documents do not agree on goes first, then the pieces with a high risk and then the rest. | [Sources](../screens/sources.md) |
| `desk/extract_passages` | The passages behind a piece of a draft, for whoever is writing it: only those that they may read. | [Drafts](../screens/drafts.md) |
| `desk/loose_list` | By subject, those that no piece uses, and how all of them have ended. | [Sources](../screens/sources.md) |
| `desk/loose_count` | How many passages there are in each state, without them. | [Sources](../screens/sources.md) |
| `desk/loose_decide` | One of the five ways out of a passage without a place. | [Sources](../screens/sources.md) |

### `desk/shift.py`

| Call | What it does | Explained in |
|---|---|---|
| `desk/shift_get` | The shift as it is now. Quality only gets the decisions that are too quick. | [The shift](../screens/shift.md) |
| `desk/shift_people` | Who can have a case: how many they have now and whether they speak its language. | [The shift](../screens/shift.md) |
| `desk/shift_assign` | Gives a case to somebody who may have it. had: who had it on the page, so that nobody takes it away from somebody who has just got it. What was being written stays with the case. | [The shift](../screens/shift.md) |

### `desk/signing.py`

| Call | What it does | Explained in |
|---|---|---|
| `desk/review_classify` | Whoever is going to sign a rule says of some cases whether they should change, before seeing what its writers have said. | [Review](../screens/reviews.md) |
| `desk/draft_risk` | What the draft's page says about its signature: the risk and why, who signs, what is left, and what became of the last request. | [Drafts](../screens/drafts.md), [Change what customers read](../processes/change-an-answer.md) |
| `desk/draft_ask` | Sends the draft to whoever can sign it. From here on, any edit withdraws it. with: the draft of the original with which it has to be published. | [Drafts](../screens/drafts.md), [Change what customers read](../processes/change-an-answer.md) |
| `desk/draft_withdraw` | Whoever sent it takes it back, to go on writing. | [Drafts](../screens/drafts.md), [Change what customers read](../processes/change-an-answer.md) |
| `desk/draft_raise_risk` | A person sees more risk than code does. Nobody can lower it. If it is waiting and that asks for more signatures, they are added. | [Drafts](../screens/drafts.md), [Review](../screens/reviews.md) |
| `desk/review_get` | A draft for whoever signs it, or for whoever wants to see what was published. | [Review](../screens/reviews.md), [Change what customers read](../processes/change-an-answer.md) |
| `desk/review_decide` | Approve, send back or reject. With the last approval it is published, in the same transaction. In high risk, evidence says what proves the sentence that is asked about, and review_by, before which day each piece has to be reviewed. | [Review](../screens/reviews.md), [Change what customers read](../processes/change-an-answer.md) |
| `desk/draft_alone` | The change of an original does not wait any more for the countries that have not been signed. Each of them goes on by itself. | [Drafts](../screens/drafts.md), [Change what customers read](../processes/change-an-answer.md) |

### `desk/sources.py`

| Call | What it does | Explained in |
|---|---|---|
| `desk/source_read` | What a document says, before saving it. It writes nothing, and it does not call the model. | [Sources](../screens/sources.md) |
| `desk/source_add` | Saves a document as a new source or, with source, as another version of one. What is saved no longer has customers' data. | [Sources](../screens/sources.md) |
| `desk/source_set` | Corrects what was said of a source, or gives it a weight. The dates are those of one version. | [Sources](../screens/sources.md) |
| `desk/source_use` | Stops using a source, or uses it again. Whoever may add it can stop it, but only who says its weight can bring it back. | [Sources](../screens/sources.md) |

### `desk/stopping.py`

| Call | What it does | Explained in |
|---|---|---|
| `desk/stop_preview` | What will happen if it is stopped. The page does not wait for this to let somebody stop it. | [Content](../screens/content.md) |
| `desk/stop_now` | Stops it at once. Only what is stopped and where can be wrong: everything else is optional. | [Content](../screens/content.md) |
| `desk/stop_list` | What is stopped now: all of it, or only what stops one piece, which may be its topic. can: where this person can stop it. | [Content](../screens/content.md) |
| `desk/stop_reason` | Why it was stopped, when there is time to write it. | [Content](../screens/content.md) |
| `desk/stop_take` | Somebody says that they are looking at it. | [Content](../screens/content.md) |
| `desk/stop_resume` | Asks to use again something stopped, as it was. | [Content](../screens/content.md) |
| `desk/stop_temporary` | Another text while it is corrected. It is translated now, so that whoever signs sees all that customers will hear. | [Content](../screens/content.md) |
| `desk/stop_versions` | What an emergency restore can go back to, with who signed each one. | [Content](../screens/content.md) |
| `desk/stop_restore` | Asks to publish at once an earlier version. | [Content](../screens/content.md) |
| `desk/stop_sign` | Another person decides on what was asked for. Never whoever asked for it. | [Content](../screens/content.md) |
| `desk/stop_withdraw` | Takes back what was asked for about a stop. | [Content](../screens/content.md) |
| `desk/stop_seen` | They have looked at a version that was restored in an emergency. | [Stop something at once](../processes/emergency-stop.md) |

### `desk/suggestions.py`

| Call | What it does | Explained in |
|---|---|---|
| `desk/suggestion_list` | What the system suggests, up to five. again: it failed, and somebody wants to try once more. | [Content](../screens/content.md) |
| `desk/suggestion_topic` | What can be improved in each article of a topic: {article: [suggestions]}. Those of the topic itself go in the articles that they are about. | [Content](../screens/content.md) |
| `desk/suggestion_set` | Somebody sets a suggestion aside, or brings it back. was: how the page showed it. | [Content](../screens/content.md) |
| `desk/topic_map` | The topics of a department, with what there is to look at in each one. | [Topic map](../screens/topics.md) |
| `desk/topic_pair` | Two articles with what each one says in each country, and the topics where they are. | [Topic map](../screens/topics.md) |
| `desk/twin_add` | Keep both, and warn when they stop matching. The figures that only one of them gives now are on purpose. | [Topic map](../screens/topics.md) |
| `desk/twin_remove` | Two articles are not linked any more. | [Topic map](../screens/topics.md) |

### `desk/testing.py`

| Call | What it does | Explained in |
|---|---|---|
| `desk/draft_test` | Asks the real model for what is not known yet, with the draft and with what is published. | [Drafts](../screens/drafts.md) |
| `desk/draft_test_stop` | Stops the test of a draft. | [Drafts](../screens/drafts.md) |
| `desk/draft_test_get` | What the panel "Does it improve?" shows. It never calls the model. | [Drafts](../screens/drafts.md) |
| `desk/draft_verdict` | What a person thinks of a new answer. Code only points things out. | [Drafts](../screens/drafts.md) |
| `desk/draft_accept_loss` | Why it goes on although something gets worse. Whoever signs sees it. | [Drafts](../screens/drafts.md) |
| `desk/draft_alternative` | Do try: keeps the wording of a topic as version A, and what is written from now on is B. do use: leaves only the one of keep, A or B. | [Drafts](../screens/drafts.md) |

### `desk/updating.py`

| Call | What it does | Explained in |
|---|---|---|
| `desk/source_compare` | What the last version changes in what is written, before anybody presses the button. | [Sources](../screens/sources.md) |
| `desk/source_apply` | Writes again the pieces that it touches, as drafts, and tells the owners of the sentences that have lost their proof. | [Sources](../screens/sources.md) |

### `desk/variants.py`

| Call | What it does | Explained in |
|---|---|---|
| `desk/market_list` | What has changed in the originals for a country, all that it says of its own and what does not exist there. | [Countries](../screens/markets.md) |
| `desk/market_get` | The three texts, what can be done with that of the country, and who would sign it. | [Countries](../screens/markets.md) |
| `desk/market_keep` | The country's text stays, and it is noted that somebody has looked at the new original. Nothing is published. | [Countries](../screens/markets.md) |
| `desk/market_save` | Puts what they have decided in a draft of theirs that only touches this country. do: change, adopt or not_here. | [Countries](../screens/markets.md) |
| `desk/market_combine` | One call to the model: the wording of the new original with what is only true in this country. It is only a proposal: the page puts it in the field, and the person saves it. | [Countries](../screens/markets.md) |

### `desk/versions.py`

| Call | What it does | Explained in |
|---|---|---|
| `desk/version_list` | All the versions of a piece, the last one first. | [Versions](../screens/versions.md) |
| `desk/version_compare` | Two versions of a piece, before and after, and what that means in each country. | [Versions](../screens/versions.md) |
| `desk/version_restore` | A draft with the text of an earlier version. Nothing is published: it is tested and signed as any other change. | [Versions](../screens/versions.md) |
| `desk/history_list` | What has reached customers and when, the last one first, by department, person and date. | [History](../screens/history.md) |
| `desk/history_pieces` | The pieces that a publication changed. | [History](../screens/history.md) |

### `desk/words.py`

| Call | What it does | Explained in |
|---|---|---|
| `desk/words_list` | The words of each concept, in every language. | [Words and texts](../screens/words.md) |
| `desk/words_texts` | The fixed texts, in every language. | [Words and texts](../screens/words.md) |
| `desk/words_text` | A fixed text in all its languages. | [Words and texts](../screens/words.md) |
| `desk/words_review` | What is left to review in a language, one by one: what is said in an emergency first, and then what is out of date. | [Words and texts](../screens/words.md) |
| `desk/words_check` | What would happen with this text or these words, before saving anything. | [Words and texts](../screens/words.md) |
| `desk/words_put` | Saves a text or some words in this person's draft, or in a new one. The value that customers get takes it out of there. was: what the page showed, to see whether it is still so. | [Words and texts](../screens/words.md) |
| `desk/words_say` | "Well said": somebody who reviews the language has read it as customers get it. | [Words and texts](../screens/words.md) |
| `desk/words_ask` | "I do not understand the original": the department that looks after it sees it in its inbox. | [Words and texts](../screens/words.md) |
