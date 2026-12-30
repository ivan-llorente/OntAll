---
title: Tables
summary: Every table of the database, what it has and the migration that made it.
also: [database, schema, postgresql, columns, sql]
---
## How to read it

The columns are in the files of `migrations/`. To see those of one table as it is now:

```
docker compose exec db psql -U assistant -c '\d draft'
```

The tables that begin with `_yoyo` or `yoyo` are of the tool that runs the migrations.

## The list

| Table | What it has | Since | Explained in |
|---|---|---|---|
| `access_request` | What is asked for about the permissions of a person. Whoever is responsible for them decides, and nothing changes until then. | 0041 | [Access](../screens/access.md) |
| `access_review` | Every six months, whoever is responsible for each person says whether they still need each permission. | 0041 | [Access](../screens/access.md) |
| `action_done` | The key stops the same action from running twice. | 0001 | [A customer changes something](../processes/a-change.md) |
| `autonomy` | What the chat does by itself in each country. It is not in the release: it changes without publishing any content, and the gate reads it before each action. It can only take away from what the level of the action allows. | 0037 | [Autonomy](../screens/autonomy.md), [Autonomy](../mechanisms/autonomy.md) |
| `autonomy_plan` | By which phases it grows, how many cases each one needs and what stops it. Another person signs it, and it is never edited: a change is another plan. | 0037 | [Autonomy](../screens/autonomy.md) |
| `backend_version` | What people decided about each version that a backend service published. Its artifacts are in files, and never change. arrived: the service already runs it, and nobody has signed its cards. signed: its cards count. replaced. | 0045 | [Backend services](../screens/backends.md) |
| `card` | The card as one assistant sees it in one market; internal content is not in the customer's rows. | 0001 | [Pieces and their links](../mechanisms/cards.md) |
| `case_action` | An action that a person prepared. The customer confirms it in the chat or, by telephone, says so to the person. | 0032 | [Cases](../screens/cases.md), [Cases](../mechanisms/cases.md) |
| `case_help` | Each time that a person asked the AI for something about a case, and what it cost. | 0032 | [Cases](../screens/cases.md), [Cases](../mechanisms/cases.md) |
| `case_message` | What a person wrote to the customer. text is what they wrote and is never lost, also if the customer got a translation. | 0032 | [Cases](../screens/cases.md), [Cases](../mechanisms/cases.md) |
| `case_moved` | When a supervisor gives a case to somebody else. Whoever had it, and whoever has it now, is told until they say that they have seen it. | 0035 | [Cases](../screens/cases.md), [Cases](../mechanisms/cases.md) |
| `change_told` | Who has to know about a published change without having signed it. | 0014 | [Review](../screens/reviews.md) |
| `check_reason` | Why a question that gets worse is accepted. Whoever signs reads it. | 0028 | [Drafts](../screens/drafts.md), [Where a failure broke](../mechanisms/diagnosis.md) |
| `clash` | Two passages, or a passage and what is published, that give another value for the same thing, country and time. | 0023 | [Sources](../screens/sources.md), [Documents that contradict each other](../mechanisms/clashes.md) |
| `clash_seen` | Somebody of Risk has looked at that answer. | 0023 | [Inbox](../screens/inbox.md) |
| `clash_use` | Where a draft says it. Its pieces cannot be signed until somebody answers, and the answer is written there. | 0023 | [Sources](../screens/sources.md) |
| `complaint` | Formal complaints. text is what the customer wrote, letter for letter, and is never changed. | 0020 | [Complaints](../screens/complaints.md) |
| `complaint_note` | What whoever looks into a complaint writes down. Internal. | 0038 | [Complaints](../screens/complaints.md) |
| `complaint_reading` | An answer in a language that nobody of the team speaks, for a language reviewer to read it before it is sent. It counts for those texts and no others. | 0038 | [Complaints](../screens/complaints.md) |
| `conversation` | Each conversation, with the release that it uses and what waits for an answer. | 0001 | [Conversations](../screens/conversations.md), [Pauses to confirm and to identify](../mechanisms/interrupts.md) |
| `disagreement` | What somebody writes in a draft against another piece: what the AI read of the two, and what a person answered. What code sees by itself is not kept: it is worked out each time. | 0046 | [Something else is already said](../mechanisms/disagreements.md) |
| `disagreement_look` | Each time that the AI looked for what does not agree with an article of a draft, and what it cost. | 0046 | [Something else is already said](../mechanisms/disagreements.md) |
| `document` | Company, languages, model and effects, as they are. | 0001 | [Words and fixed texts](../mechanisms/words-texts.md) |
| `draft` | Changes to the content that customers do not see yet. A draft is a set of edits on top of what is published. | 0008 | [Drafts](../screens/drafts.md) |
| `draft_alternative` | Version A of a topic, kept while version B is written in the draft itself. | 0012 | [Drafts](../screens/drafts.md) |
| `draft_answer` | A whole conversation in each content, for each article and country where the text changes. | 0012 | [Drafts](../screens/drafts.md) |
| `draft_author` | Everybody who edited it, also if their edit was undone. None of them can sign it. | 0008 | [Drafts](../screens/drafts.md) |
| `draft_edit` | A piece as the draft leaves it. | 0008 | [Drafts](../screens/drafts.md) |
| `draft_step` | What somebody did in a draft to change how the content is organised. Each one is several ordinary edits (draft_edit) that are undone together. | 0027 | [Drafts](../screens/drafts.md), [Move, split or join](../processes/move-split-join.md) |
| `draft_test` | Whether a draft improves what is published: each test asks the same in both contents. Its phrases are in finding_run and finding_result. | 0012 | [Drafts](../screens/drafts.md) |
| `event` | Each thing that happened in a conversation, in order. | 0001 | [Conversations](../screens/conversations.md), [The trace of a conversation](../mechanisms/tracing.md) |
| `event_text` | What was said in the chat, in the language of the person who has the case. The original stays in the event. | 0032 | [Conversations](../screens/conversations.md), [The trace of a conversation](../mechanisms/tracing.md) |
| `evidence` | The passages that prove each sentence that the AI wrote. It stays with the draft and, through it, with the release that published it. | 0019 | [Sources](../screens/sources.md), [From documents to pieces](../mechanisms/sources-extraction.md) |
| `exception_request` | What a person may not do because of a policy that admits exceptions, asked of whoever may authorise it. It counts for one action, one thing, those values and until expires, and once. | 0035 | [The shift](../screens/shift.md), [Exceptions](../mechanisms/exceptions.md) |
| `experiment` | The history of the tests with a real model. Loading cards or resetting the data deletes nothing here. | 0002 | [Experiments](../screens/experiments.md) |
| `experiment_result` | Each reply of an experiment, and what is wrong in it. | 0002 | [Experiments](../screens/experiments.md) |
| `extraction` | One step of a run: reading the passages of some sources, or writing the pieces of one topic. | 0019 | [Sources](../screens/sources.md), [From documents to pieces](../mechanisms/sources-extraction.md) |
| `failure` | The tests that fail, until somebody closes them. While one is open, the same test failing in another run adds nothing here: its runs are in experiment_result. | 0022 | [Experiments](../screens/experiments.md), [Where a failure broke](../mechanisms/diagnosis.md) |
| `fault_decision` | What was decided about a report, for each piece that the reply used. | 0017 | [Inbox](../screens/inbox.md) |
| `fault_report` | What somebody says is wrong in a reply. It changes nothing by itself: a person looks at it. | 0011 | [Cases](../screens/cases.md) |
| `finding_result` | Which topic opened with each phrase. | 0010 | [How topics are found](../screens/finding.md) |
| `finding_run` | One run over many phrases. | 0010 | [How topics are found](../screens/finding.md) |
| `finding_seen` | What the assistant had to choose with, as fingerprints, to recognise the same text in another release. | 0010 | [How topics are found](../screens/finding.md) |
| `flow_case` | OntAll Flows. A case of the work of operations. What it is about and what is known of it are in facts, with the names that its card gives them. working: the program can go on. person: somebody has to do the next step. signature. | 0044 | [Flow cases](../screens/flows.md) |
| `flow_effect` | What the simulated systems of the flows have done. The key is that of the request, so the same one is done only once. | 0044 | [Flow cases](../screens/flows.md) |
| `flow_step` | Each thing that happened in a case of a flow: who did it, and what. | 0044 | [Flow cases](../screens/flows.md) |
| `full_check` | Each full check of a draft, with its two experiments. | 0028 | [Drafts](../screens/drafts.md) |
| `gate_value` | What the gate looked at in each decision, apart from the event so that it can be deleted and the result stays. | 0030 | [The gate](../mechanisms/gate.md) |
| `hint` | What whoever writes may know of a reserved question that gets worse. | 0028 | [Drafts](../screens/drafts.md) |
| `human_agent` | The invented human agents, with their department, country and limit. | 0001 | [A request reaches a person](../processes/to-a-person.md) |
| `loose_passage` | What a person decided about a passage that no piece uses. | 0019 | [Sources](../screens/sources.md) |
| `passage` | A paragraph, a row with its headings, a note... in the words of the document. | 0015 | [Sources](../screens/sources.md), [From documents to pieces](../mechanisms/sources-extraction.md) |
| `passage_read` | What the model understood of a passage, checked by code. Only the last time. | 0019 | [Sources](../screens/sources.md), [From documents to pieces](../mechanisms/sources-extraction.md) |
| `permission` | An empty list means all of them. | 0004 | [Access](../screens/access.md) |
| `person` | Who uses the console, what each one may do, and what they did. Customers and the assistant never reach these tables. | 0004 | [Give, cover and suspend access](../processes/give-access.md) |
| `phrase` | What a customer would say, and what it should open. | 0010 | [How topics are found](../screens/finding.md) |
| `piece_opened` | The last time that each person opened a piece that the AI wrote, to say which ones they have not read before sending them. | 0023 | [Drafts](../screens/drafts.md) |
| `piece_version` | Each version of each piece, with who signed it. | 0018 | [Versions](../screens/versions.md) |
| `plan_signature` | Who signed or rejected each plan of autonomy. | 0037 | [Autonomy](../screens/autonomy.md) |
| `promise_check` | Whether each promise of passing the case to a team was kept, looked at some minutes later. | 0030 | [The trace of a conversation](../mechanisms/tracing.md) |
| `proof_lost` | A published sentence whose documents no longer prove it. It stays as it is until somebody decides. | 0023 | [Inbox](../screens/inbox.md) |
| `proposal` | What somebody asked the AI to change in a piece, in their own words, what it proposed and what became of it. A proposal touches nothing until a person uses it. | 0024 | [Drafts](../screens/drafts.md) |
| `publication` | Each time that a release begins to be the one that customers get. | 0018 | [Releases](../mechanisms/releases.md) |
| `reading` | What a person thinks after reading one of the sample. | 0036 | [What to fix](../screens/quality.md), [What to fix](../mechanisms/what-to-fix.md) |
| `record` | What was done from the console, by whom and about what. Only grows. | 0004 | [The trace of a conversation](../mechanisms/tracing.md), [The way of a message](../mechanisms/turn.md) |
| `rehearsal` | An invented customer of a draft, and what a person has said of its failure. | 0048 | [Invented customers](../mechanisms/invented-customers.md) |
| `rehearsal_confirmed` | An article without a source that can be read: somebody has looked at its figures and conditions. | 0048 | [Invented customers](../mechanisms/invented-customers.md) |
| `rehearsal_facts` | What the source of an article says, sentence by sentence, checked by code. Only the last reading. | 0048 | [Invented customers](../mechanisms/invented-customers.md) |
| `rehearsal_run` | Each round of the invented customers of a draft, with what it cost. | 0048 | [Invented customers](../mechanisms/invented-customers.md) |
| `rehearsal_talk` | One conversation of one of them with the real assistant, that has the draft in front. | 0048 | [Invented customers](../mechanisms/invented-customers.md) |
| `release` | Knowledge. A release never changes once loaded: a new load is a new release, so it can be undone. | 0001 | [Releases](../mechanisms/releases.md) |
| `remark` | What the staff writes beside a trace or a piece: neither is changed by it. A finding of independent control goes to the owner, who answers it. | 0030 | [Conversations](../screens/conversations.md), [What to fix](../mechanisms/what-to-fix.md) |
| `replay` | What the gate would have decided with the rules of a draft, in the decisions of the last days. content says of which text: with another one, it does not count. | 0034 | [Policies](../screens/policies.md) |
| `replay_case` | The decisions that change and that a person looks at one by one. An invented one is at the limit of what changes, for when there are few real ones. | 0034 | [Policies](../screens/policies.md) |
| `replay_check` | The same question for whoever signs, who answers it for some cases before seeing the answers of whoever wrote the change. | 0034 | [Policies](../screens/policies.md) |
| `reveal` | Who has seen a hidden datum, which one and why. It only opens that one, for that person, until the time says. | 0030 | [Conversations](../screens/conversations.md), [The trace of a conversation](../mechanisms/tracing.md) |
| `review_date` | Before which day somebody has to look again at what a piece says. It is not in its text, so a new date makes no version and no release. The last row of a piece and a place is the one in force, whatever its version. | 0040 | [Content](../screens/content.md), [Review dates](../mechanisms/expiry.md) |
| `review_item` | Without a decision it waits. none: nobody answered in time, and it was suspended. | 0041 | [Access](../screens/access.md) |
| `review_notice` | The notices before that day, for each person. The next one takes the place of the one before. | 0040 | [Content](../screens/content.md), [Review dates](../mechanisms/expiry.md) |
| `review_opened` | The first time that each person who can sign a request had it in front of them. | 0017 | [Review](../screens/reviews.md) |
| `rule_sound` | How a refusal sounds in the languages of the customers. It is a sample of a model: each conversation words it again. | 0034 | [Policies](../screens/policies.md) |
| `second_signature` | An action of a person on a customer's data that somebody else has to sign: for that action, that thing, those values and until expires, and once. asked: it waits for a signature. more. | 0039 | [Second signatures](../screens/signatures.md) |
| `setting_change` | What each request changes. A key can only be in one pending request. | 0006 | [Settings](../screens/settings.md) |
| `setting_request` | One or more changes, that are signed or rejected together. | 0006 | [Settings](../screens/settings.md) |
| `shadow_proposal` | In shadow, what the chat would have asked for, to compare it with what the person did. Neither the customer, nor the assistant, nor that person sees it. | 0037 | [Autonomy](../screens/autonomy.md), [Autonomy](../mechanisms/autonomy.md) |
| `should_hide` | What code did not hide and somebody has said that it should be. It is hidden in that conversation from then on, and it goes with the values. | 0030 | [Conversations](../screens/conversations.md), [The trace of a conversation](../mechanisms/tracing.md) |
| `signal_group` | What to fix today: what is seen in the conversations of the last days, together when it is the same thing. Code works it out once an hour (desk/quality.py), and people decide on it. | 0036 | [What to fix](../screens/quality.md), [What to fix](../mechanisms/what-to-fix.md) |
| `signal_run` | The last time that it was worked out. | 0036 | [What to fix](../screens/quality.md), [What to fix](../mechanisms/what-to-fix.md) |
| `signature` | What each one decided. One that approved does not count if their permission ends before it is published. | 0014 | [Review](../screens/reviews.md), [Change what customers read](../processes/change-an-answer.md) |
| `signature_needed` | Each person who has to sign. The setting was read when it was sent, so changing it later does not touch these. | 0014 | [Review](../screens/reviews.md), [Change what customers read](../processes/change-an-answer.md) |
| `signature_request` | Each time that somebody asked for the signature of a draft. | 0014 | [Review](../screens/reviews.md), [Change what customers read](../processes/change-an-answer.md) |
| `snapshot` | What Strands saves of each conversation. | 0001 | [From a problem in the conversations to its fix](../processes/problem-to-fix.md), [Pauses to confirm and to identify](../mechanisms/interrupts.md) |
| `source` | The documents of the company, read into passages. The assistant never searches in them: they are what the cards will be written from. | 0015 | [Sources](../screens/sources.md) |
| `source_card` | The card as written, with all its markets. | 0001 | [From documents to pieces](../mechanisms/sources-extraction.md) |
| `source_file` | The file as it came. Not there if it had customers' data. | 0015 | [Sources](../screens/sources.md) |
| `source_version` | Each file loaded. The earlier ones stay. | 0015 | [Sources](../screens/sources.md) |
| `stop` | What somebody has stopped, because it was doing harm. It is not in the release: the chat looks at it in every turn, also in the conversations that were already open. | 0033 | [Content](../screens/content.md), [Stops](../mechanisms/stops.md) |
| `stop_request` | What somebody asks for about a stop, and another person signs: to go on as it was, an earlier version at once, or a text for some hours. | 0033 | [Content](../screens/content.md), [Stops](../mechanisms/stops.md) |
| `stop_told` | Who has to look at a version that was restored without the usual door. | 0033 | [Content](../screens/content.md), [Stops](../mechanisms/stops.md) |
| `suggestion` | What code suggests for the content, and what somebody said of it. | 0029 | [Content](../screens/content.md), [Suggestions](../mechanisms/suggestions.md) |
| `suggestion_run` | The releases already looked at. One that is not here is still waiting for it. | 0029 | [Content](../screens/content.md), [Suggestions](../mechanisms/suggestions.md) |
| `support_case` | Each conversation that waits for a person, with what they need to attend it. | 0001 | [Cases](../screens/cases.md), [Cases](../mechanisms/cases.md) |
| `system_change` | What the simulated system has carried out. It answers by the key of the request, as a real one should. It goes with the action only so that "Reset data" deletes both. | 0013 | [A customer changes something](../processes/a-change.md) |
| `test_item` | The prepared questions, requests and conversations. They come from the files, and each change is a new version, so that a result always says exactly what was asked and what was expected. | 0009 | [Tests](../screens/tests.md) |
| `test_mark` | Of a test, whatever its version. | 0028 | [Tests](../screens/tests.md) |
| `text_question` | A reviewer does not understand the original. The department that looks after it sees it in its inbox. | 0021 | [Words and texts](../screens/words.md) |
| `text_review` | What is known of a text with that original. Of the same four, the last row counts. Without any, an AI wrote it and nobody has reviewed it. | 0021 | [Words and texts](../screens/words.md) |
| `thing` | Live data. A space is one company's data; the evaluation gives each conversation its own. | 0001 | [The database, and keeping customers apart](../mechanisms/database.md) |
| `to_sign` | What a customer has to finish in the app. | 0001 | [A customer changes something](../processes/a-change.md) |
| `twin` | Two articles that somebody keeps apart on purpose, and that have to go on giving the same figures. | 0029 | [Topic map](../screens/topics.md), [Suggestions](../mechanisms/suggestions.md) |
| `urgent_warning` | Urgent warnings, such as a theft, from whoever has not signed in: only to count them, so that one browser does not fill the team with cases. browser is a random name that the page keeps in it. | 0016 | [The customer's chat](../screens/chat.md), [Visitors and representatives](../mechanisms/people-outside.md) |
| `variant_review` | A country has its own text and the original changes: nothing changes there by itself, and its reviewer has to know. One row for each time that somebody has to look. | 0031 | [Countries](../screens/markets.md) |
