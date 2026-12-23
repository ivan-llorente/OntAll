-- depends: 0026.correct-a-test

-- What is needed to rebuild a conversation, and to delete in time what is only needed for a while.
-- `last_at`: the last turn. `number`: how the staff calls it. The id is never shown to them, because whoever has it can write as the customer.
-- `test`: somebody of the staff was trying the assistant. `forgotten`: when the values and the figures of its messages were deleted
alter table conversation add column last_at timestamptz not null default now(), add column number bigint generated always as identity unique,
  add column test boolean not null default false, add column forgotten timestamptz;
update conversation c set last_at = coalesce((select max(at) from event e where e.conversation = c.id), c.started);
create index conversation_by_last on conversation (space, last_at);
create index conversation_to_forget on conversation (last_at) where forgotten is null;

-- What the gate looked at in each decision, apart from the event so that it can be deleted and the result stays.
create table gate_value (
  event bigint not null references event on delete cascade,
  position smallint not null,              -- the check, 1 for the first one. 0: what was asked for
  name text not null, value jsonb not null,      -- card.maximum_limit, parameter.new_limit. Never who the customer is
  expires timestamptz not null,
  primary key (event, position, name));
create index gate_value_by_expires on gate_value (expires);
insert into gate_value (event, position, name, value, expires)
  select e.id, 0, 'parameter.' || p.key, p.value, e.at + interval '90 days' from event e, jsonb_each(e.body->'parameters') p
  where e.body->>'kind' = 'decision' and jsonb_typeof(e.body->'parameters') = 'object' and p.value <> 'null';
update event set body = body - 'parameters' where body->>'kind' = 'decision' and body ? 'parameters';
create index event_by_kind on event ((body->>'kind'), at) where body->>'kind' in ('shown', 'decision');

-- Whether each promise of passing the case to a team was kept, looked at some minutes later.
create table promise_check (
  event bigint primary key references event on delete cascade,      -- the message that promised it
  team text not null, arrived boolean not null, "case" text,        -- the case that was found
  at timestamptz not null default now());

-- Who has seen a hidden datum, which one and why. It only opens that one, for that person, until the time says.
create table reveal (
  id bigint generated always as identity primary key, conversation text not null references conversation on delete cascade, person text not null,
  field text not null,                     -- what it is and a mark of which one: phone:3f2a... Never the datum
  reason text not null check (reason <> ''), "case" text not null, at timestamptz not null, until timestamptz not null);
create index reveal_by_conversation on reveal (conversation, person, until);

-- What code did not hide and somebody has said that it should be. It is hidden in that conversation from then on, and it goes with the values.
create table should_hide (
  id bigint generated always as identity primary key, conversation text not null references conversation on delete cascade, person text not null, text text not null, at timestamptz not null default now());
create index should_hide_by_conversation on should_hide (conversation);

-- What the staff writes beside a trace or a piece: neither is changed by it. A finding of independent control goes to the owner, who answers it.
create table remark (
  id bigint generated always as identity primary key, company text not null, person text not null, text text not null check (text <> ''), at timestamptz not null default now(),
  conversation text references conversation on delete cascade, kind text, card text,      -- what it is about: a conversation or a piece
  finding boolean not null default false, department text,                                -- whose it is, if it is a finding
  answer text, answered_by text, answered_at timestamptz,
  check ((conversation is null) <> (card is null) and (kind is null) = (card is null)));
create index remark_by_company on remark (company, finding, id);
create index remark_by_conversation on remark (conversation);

-- A draft may begin in a turn of a conversation
alter table draft drop constraint draft_origin_check, add constraint draft_origin_check check (origin in ('person', 'ai', 'failure', 'report', 'version', 'conversation')),
  add column turn bigint references event on delete set null;
create index draft_by_turn on draft (turn) where turn is not null;
