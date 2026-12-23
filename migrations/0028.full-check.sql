-- depends: 0027.organising

-- The full check: before a draft is signed, all the tests are asked several times with it and with what is published, to know that nothing gets worse.
alter table experiment add column purpose text not null default 'run' check (purpose in ('run', 'check'));      -- check: one of the two sides of a full check
alter table experiment_result add column from_experiment bigint;      -- the earlier one that it was copied from, if it was not asked again. It cost nothing here

create table full_check (
  id bigint generated always as identity primary key, draft bigint not null references draft on delete cascade,
  revision int not null,                   -- of the draft when it began
  content text not null,                   -- a fingerprint of what the draft changes. The check counts while the draft says exactly this
  release bigint not null, against bigint not null,      -- the draft, and what was published. Numbers, not references: they stay when a release is deleted
  before_experiment bigint references experiment on delete set null, after_experiment bigint references experiment on delete set null,
  provider text not null, model text not null, code text,
  repeat int not null,                     -- how many times each question is asked on each side. Those that change are asked more
  items jsonb not null,                    -- what it asks, in its order: [set, test, version]
  started timestamptz not null default now(), finished timestamptz,
  verdict text check (verdict in ('ok', 'reason', 'blocked', 'incomplete', 'invalid')), summary jsonb not null default '{}',      -- what came out when it ended. What counts now is worked out again, because marks and reasons change
  used jsonb not null default '{}', cost double precision);
create index full_check_by_draft on full_check (draft, id);

create table check_reason (                -- why a question that gets worse is accepted. Whoever signs reads it
  "check" bigint not null references full_check on delete cascade, item text not null, reason text not null check (reason <> ''),
  by text not null, at timestamptz not null default now(), primary key ("check", item));
create table hint (                        -- what whoever writes may know of a reserved question that gets worse
  "check" bigint not null references full_check on delete cascade, item text not null, text text not null check (text <> ''),
  by text not null, at timestamptz not null default now(), primary key ("check", item));

create table test_mark (                   -- of a test, whatever its version
  company text not null, item text not null,
  critical text check (critical in ('scam', 'life', 'money', 'tax')),      -- why it is critical: if it gets worse, the draft cannot be signed
  agreed_by text, agreed_at timestamptz,   -- those proposed in the files do not count until an owner has reviewed them
  reserved boolean not null default false, -- whoever writes the content does not see it
  by text not null, at timestamptz not null default now(), primary key (company, item));
