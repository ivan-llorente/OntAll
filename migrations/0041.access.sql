-- depends: 0040.expiry-dates

-- What is asked for about the permissions of a person. Whoever is responsible for them decides, and nothing changes until then.
create table access_request (
  id bigint generated always as identity primary key, company text not null, person text not null,
  what text not null check (what in ('give', 'cover', 'reduce', 'remove', 'resume')),
  permission bigint references permission on delete cascade,      -- the one that is reduced, removed or used again. Empty if it gives new ones, or if the whole person is let in again
  reason text not null check (reason <> ''), asked_by text not null, at timestamptz not null default now(),
  state text not null default 'pending' check (state in ('pending', 'accepted', 'refused', 'withdrawn')),
  decided_by text,                         -- the id of a person, or the name of a management that does not use the console
  noted_by text,                           -- who wrote down the answer of that management
  answered date, how text,                 -- when that management answered, and how it was received
  why_not text not null default '', decided_at timestamptz,
  foreign key (company, person) references person on delete cascade,
  check ((state in ('accepted', 'refused')) = (decided_by is not null)), check (decided_by is distinct from person and noted_by is distinct from person and asked_by <> person));
create index access_request_pending on access_request (company, person) where state = 'pending';

-- A permission counts only while it is active and between its dates. One that ends stays here, so that it is known who had what
alter table permission
  add column reason text not null default '',
  add column state text not null default 'active' check (state in ('pending', 'active', 'suspended', 'ended')),
  add column accepted_by text,             -- whoever is responsible for the person: an id, or the name of a management. Empty for those of load.py
  add column request bigint references access_request on delete set null;      -- the one that asked for it

-- Every six months, whoever is responsible for each person says whether they still need each permission
create table access_review (
  id bigint generated always as identity primary key, company text not null, begun date not null, due date not null,
  by text not null, check (due > begun));      -- by: who began it, or the program
create index access_review_by_company on access_review (company, id);
create table review_item (                 -- without a decision it waits. `none`: nobody answered in time, and it was suspended
  review bigint not null references access_review on delete cascade, permission bigint not null references permission on delete cascade,
  decision text check (decision in ('keep', 'reduce', 'remove', 'none')), decided_by text, noted_by text, answered date, how text, reason text not null default '', at timestamptz,
  primary key (review, permission), check ((decision is null) = (at is null)), check ((decision is null) = (decided_by is null)));
