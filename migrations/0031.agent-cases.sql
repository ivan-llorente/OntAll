-- depends: 0030.conversation-trace

-- The case as a person works on it. `kind` is worked out from what the chat passed, so it can never say another thing.
-- `state`: open, for_customer (they have to answer), passed (another team goes on with it, in its own case) or solved. With `closed`, nobody has it any more
alter table support_case add column kind text not null generated always as (case when body->>'reason' = 'complaint' then 'complaint' when body #>> '{escalation,urgent}' = 'true' then 'urgent' else 'request' end) stored,
  add column state text not null default 'open' check (state in ('open', 'for_customer', 'passed', 'solved')),
  add column assigned text,                -- the person of the staff who took it
  add column due date,                     -- the last day to answer. Only a complaint has one, from its own rules
  add column closed timestamptz,
  add column outcome text,                 -- what was agreed, in a sentence. The chat knows it if the customer comes back
  add column passed_from text references support_case on delete set null,      -- the case of the team that had it before
  add check ((closed is not null) = (state in ('passed', 'solved')));
update support_case set due = (body #>> '{complaint,answer_before}')::date where body #>> '{complaint,answer_before}' is not null;
create index support_case_open on support_case (space, assigned) where closed is null and not waiting;
create index support_case_by_customer on support_case (space, (body->>'customer'), closed) where outcome is not null;

-- What a person wrote to the customer. `text` is what they wrote and is never lost, also if the customer got a translation
create table case_message (
  id bigint generated always as identity primary key, case_id text not null references support_case on delete cascade,
  from_kind text not null check (from_kind = 'care'),                     -- what the customer writes is in the events of the conversation
  by text not null, text text not null, language text not null,           -- the language in which the customer got it
  translated text, written_in text not null,                              -- the translation that the customer got, if there was one, and the language of `text`
  sources jsonb not null default '[]',     -- what each sentence rests on, if it began as a draft of the AI: [{text, refs: [{kind, id, version}]}]
  reason text,                             -- why it was sent although it could go against what must never be promised
  at timestamptz not null default now());
create index case_message_by_case on case_message (case_id, id);

-- An action that a person prepared. The customer confirms it in the chat or, by telephone, says so to the person
create table case_action (
  id bigint generated always as identity primary key, case_id text not null references support_case on delete cascade,
  action text not null, target text not null, parameters jsonb not null, by text not null, agent text not null,
  state text not null default 'waiting' check (state in ('waiting', 'running', 'done', 'failed', 'unknown', 'declined', 'refused', 'withdrawn', 'to_sign')),
  by_phone boolean not null default false, -- the customer confirmed it by telephone
  verified boolean not null default false, -- they proved who they are for it
  seen jsonb, note text not null default '',      -- what they had in front of them, {"now": value}, and what code told them
  at timestamptz not null default now(), ended timestamptz);
create index case_action_by_case on case_action (case_id, id);

-- What was said in the chat, in the language of the person who has the case. The original stays in the event
create table event_text (
  event bigint not null references event on delete cascade, position smallint not null, language text not null, text text not null, primary key (event, position, language));

-- Each time that a person asked the AI for something about a case, and what it cost
create table case_help (
  id bigint generated always as identity primary key, case_id text not null references support_case on delete cascade,
  kind text not null check (kind in ('draft', 'translation', 'conversation')),
  by text not null, provider text not null, model text not null, used jsonb not null, cost double precision,
  result jsonb,                            -- empty if nothing that could be used came
  at timestamptz not null default now());
create index case_help_by_case on case_help (case_id, id);

-- Human agents report a piece, not a reply of the chat: they say who they are, and whether it can do harm now
alter table fault_report alter column message drop not null, add column by text, add column harm boolean not null default false,
  add column case_id text references support_case on delete set null,
  drop constraint fault_report_conversation_message_from_kind_key,
  add check (from_kind <> 'customer' or message is not null), add check (from_kind <> 'care' or by is not null);
create unique index fault_report_of_a_reply on fault_report (conversation, message) where from_kind = 'customer';
create unique index fault_report_of_a_case on fault_report (case_id, by, kind, (cards->0->>'kind'), (cards->0->>'id')) where from_kind = 'care';
