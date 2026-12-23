-- depends: 0035.supervisors-shift

-- What to fix today: what is seen in the conversations of the last days, together when it is the same thing. Code works it out once an hour (desk/quality.py),
-- and people decide on it. The conversations that measure.py invents have groups of their own.
create table signal_group (
  id bigint generated always as identity primary key, company text not null, invented boolean not null default false,
  kind text not null check (kind in ('unused', 'no_answer', 'unfair', 'promise', 'again', 'fault', 'confused')),
  market text not null default '', department text not null default '',      -- empty if it is not known
  mark text not null default '',           -- what else makes it one thing: "topic:card-limits", "action:change-limit policy:fraud-hold"
  words text[] not null default '{}',      -- of what nobody could answer: the roots of the main words that its summaries share
  pieces jsonb not null default '[]',      -- [{kind, id}]
  languages text[] not null default '{}',
  conversations bigint[] not null default '{}', events bigint[] not null default '{}',      -- the numbers of the conversations and, for each one, the message of the customer. 0 if there is none. The first one gives the group its name
  affected int not null default 0,         -- customers, not messages
  facts jsonb not null default '{}',       -- the other figures that the page says
  divided boolean not null default false,  -- somebody took it out of another one by hand
  state text not null default 'open' check (state in ('open', 'not_problem', 'fixing')),
  by text, reason text not null default '', at timestamptz,      -- who said the state, why and when
  affected_then int,                       -- how many there were when somebody said that it is not a problem. It comes back if it grows by half
  back boolean not null default false,     -- it came back by itself
  draft bigint references draft on delete set null,
  since timestamptz,                       -- a change about it was published: only what came later counts
  assigned text, assigned_by text, assigned_at timestamptz,
  revision int not null default 0,         -- goes up with each decision of a person
  updated timestamptz not null default now(),
  check (state <> 'not_problem' or reason <> ''));
create index signal_group_by_company on signal_group (company, invented, affected desc);

create table signal_run (                  -- the last time that it was worked out
  company text not null, invented boolean not null, at timestamptz not null, seconds double precision not null,
  mark text not null,                      -- what there was. If it is still the same, there is nothing to work out
  figures jsonb not null,                  -- the conversations solved without a person, by country and language, and those that can be read this week
  primary key (company, invented));

-- What a person thinks after reading one of the sample
create table reading (
  id bigint generated always as identity primary key,
  what text not null check (what in ('solved', 'said', 'signature')),       -- whether it was solved for the customer, whether it is well said in its language, and whether a signature was well decided
  conversation bigint references conversation (number) on delete cascade, signature bigint references signature on delete cascade,
  by text not null, verdict text not null, note text not null default '', at timestamptz not null default now(),
  check ((what = 'signature') = (signature is not null) and (what = 'signature') = (conversation is null)),
  check (verdict in ('yes', 'no', 'unknown') and what = 'solved' or verdict in ('well', 'understood', 'wrong') and what = 'said' or verdict in ('well', 'should_not', 'unknown') and what = 'signature'));
create unique index reading_of_conversation on reading (what, conversation) where conversation is not null;
create unique index reading_of_signature on reading (signature) where signature is not null;

create index conversation_by_customer on conversation (space, (session->>'customer'), started);
create index event_of_topics on event (space, at) where body->>'kind' = 'topic';
create index case_action_by_time on case_action (at);
create index support_case_by_time on support_case (space, at);

alter table draft drop constraint draft_origin_check, add constraint draft_origin_check check (origin in ('person', 'ai', 'failure', 'report', 'version', 'conversation', 'signal'));
