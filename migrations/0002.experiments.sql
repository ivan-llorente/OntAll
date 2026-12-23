-- depends: 0001.first-tables

-- The history of the tests with a real model. Loading cards or resetting the data deletes nothing here.
create table experiment (
  id bigint generated always as identity primary key, company text not null, started timestamptz not null default now(), finished timestamptz,
  provider text not null, model text not null, release bigint references release on delete set null,
  code text,                               -- which version of the program ran, as a short fingerprint of its files
  chosen jsonb not null default '{}',      -- which tests: one set, only some, or those that failed in another experiment
  note text not null default '', planned int not null, used jsonb not null default '{}', cost double precision,
  source text unique);                     -- the file it came from, if it was brought in from one
create table experiment_result (
  experiment bigint not null references experiment on delete cascade, position int not null, kind text not null, language text not null,
  about text,                              -- the customer, or the market: the same question can be right in one and wrong in another
  asked text not null, reply text not null, problems jsonb not null, trace jsonb not null, primary key (experiment, position));
