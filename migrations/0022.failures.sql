-- depends: 0021.words-and-texts

-- The tests that fail, until somebody closes them. While one is open, the same test failing in another run adds nothing here: its runs are in experiment_result.
create table failure (
  id bigint generated always as identity primary key, company text not null, item text not null,      -- test_item.id
  first_experiment bigint not null references experiment on delete cascade,      -- the run where it was seen first
  state text not null default 'new' check (state in ('new', 'looking', 'watching', 'assigned', 'solved', 'accepted')),      -- watching: it failed once and then always passed. solved: code closed it. accepted: a person did
  correct_for_customer text check (correct_for_customer in ('yes', 'no', 'unknown')),      -- of the reply that does not pass, said by a person
  cause text check (cause in ('missing', 'topic', 'card', 'country', 'assistant', 'unknown')), cause_why text not null default '',
  assigned text,                           -- the id of a person. Empty: nobody has looked at it or, if somebody has, it is with Quality
  reader text,                             -- the person who was asked to say whether the reply is correct, because they know its language
  probe jsonb not null default '{}',       -- the last result of each check: text, topic, card and confirm
  draft bigint references draft on delete set null,      -- the one that was opened to correct it
  closed_by_experiment bigint references experiment on delete set null, closed_why text not null default '', closed timestamptz,
  updated timestamptz not null default now(),
  check ((closed is not null) = (state in ('solved', 'accepted'))), check (cause is null or correct_for_customer = 'no'));
create unique index failure_open on failure (company, item) where closed is null;
create index failure_by_person on failure (company, assigned) where closed is null;
create index experiment_result_by_item on experiment_result (item, experiment) where attempt = 1;
