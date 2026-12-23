-- depends: 0009.results-to-trust

-- What somebody says is wrong in a reply. It changes nothing by itself: a person looks at it.
create table fault_report (
  id bigint generated always as identity primary key, company text not null, conversation text not null references conversation on delete cascade,
  message bigint not null,                 -- the reply: event.id, of the kind 'reply'
  from_kind text not null check (from_kind in ('customer', 'care')),     -- customer, or the human agent who had the case
  kind text not null,                      -- not_true, no_answer, not_clear
  note text not null default '',
  cards jsonb not null default '[]',       -- the pieces that the reply used or, if it named none, the topics it opened: [{kind, id}]
  release bigint references release on delete set null, market text not null, language text not null,
  state text not null default 'open', at timestamptz not null default now(),
  unique (conversation, message, from_kind));       -- said again, the last one counts
create index fault_report_by_company on fault_report (company, state, id);

-- What happened in a conversation without the agent, while it could be answering, for it to know the next time: a list of sentences. Only grows,
-- and the session says how many it has heard
alter table conversation add column aside jsonb not null default '[]';
