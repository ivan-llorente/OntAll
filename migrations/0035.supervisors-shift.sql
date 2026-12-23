-- depends: 0034.policy-replays

-- When a case has to be answered, counted in the hours of its team when the case begins, so a later change of settings.yaml does not break what the customer was told.
-- `answer_by`: nothing if there is no term, or while the customer has to answer. `hurry`: from then on it goes up. `late`: the last term that was not met
alter table support_case add column answer_by timestamptz, add column hurry timestamptz, add column late timestamptz,
  add column reply jsonb;                  -- what is being written to the customer, {text, by, at}, so that it is not lost if somebody else gets the case

-- What a person may not do because of a policy that admits exceptions, asked of whoever may authorise it. It counts for one action, one thing, those values and until `expires`, and once
create table exception_request (
  id bigint generated always as identity primary key, case_id text not null references support_case on delete cascade,
  action text not null, target text not null, parameters jsonb not null, policy text not null, reason text not null,
  asked_by text not null, at timestamptz not null default now(),
  state text not null default 'asked' check (state in ('asked', 'authorised', 'refused', 'another', 'withdrawn', 'used')),
  decided_by text, decided_at timestamptz, expires timestamptz,
  other jsonb,                             -- the values that whoever decides would accept, if they asked for others. They need a request of their own
  note text not null default '',
  key text,                                -- the change that used it, as in action_done
  opened jsonb not null default '{}',      -- when each person who may decide had it in front of them: {person: moment}
  check (asked_by is distinct from decided_by),
  check (state <> 'authorised' or decided_by is not null and expires is not null), check ((state = 'used') = (key is not null)));
create unique index exception_request_asked on exception_request (case_id, action, target) where state = 'asked';
create index exception_request_by_case on exception_request (case_id, id);
create index exception_request_decided on exception_request (decided_by, decided_at) where decided_by is not null;
alter table case_action add column exception bigint references exception_request on delete set null;

-- When a supervisor gives a case to somebody else. Whoever had it, and whoever has it now, is told until they say that they have seen it
create table case_moved (
  id bigint generated always as identity primary key, case_id text not null references support_case on delete cascade,
  from_person text, to_person text not null, by text not null, at timestamptz not null default now(),
  seen text[] not null default '{}');
create index case_moved_by_case on case_moved (case_id);

-- The languages in which each person attends. Nothing: nobody has written them
alter table person add column speaks text[];
