-- depends: 0013.what-really-happened

-- Signing a draft and publishing it. A request is of one revision of the draft: any edit ends it, and the next one is another row.
alter table draft
  add column risk text check (risk in ('low', 'medium', 'high')),      -- the one that code calculated when the signature was asked for, or a higher one that a person gave it
  add column risk_why jsonb not null default '[]',                     -- its reasons: {level, text, kind, card, name}
  add column risk_raised text check (risk_raised in ('medium', 'high')), add column risk_raised_by text, add column risk_raised_why text,      -- by a person. Nobody can lower it
  add column release bigint references release on delete set null;     -- the one that published it

create table signature_request (
  id bigint generated always as identity primary key, draft bigint not null references draft on delete cascade, revision int not null,
  reason text not null check (reason <> ''),       -- why the change is made
  setting text not null,                           -- the one that said how many people sign (assistant/settings.py)
  edits jsonb not null,                            -- what the draft changed when it was sent, to say what is different if somebody changes it
  asked_by text not null, at timestamptz not null default now(),
  stuck text,                                      -- why it could not be published when the last person signed, if that happened
  ended text check (ended in ('withdrawn', 'returned', 'rejected', 'published')), ended_by text, ended_at timestamptz,      -- empty while it waits
  check ((ended is null) = (ended_at is null)));
create unique index signature_request_waiting on signature_request (draft) where ended is null;

create table signature_needed (            -- each person who has to sign. The setting was read when it was sent, so changing it later does not touch these
  request bigint not null references signature_request on delete cascade, position smallint not null check (position between 1 and 3),
  keys text[] not null,                    -- the permissions that may sign it: any of them
  primary key (request, position));

create table signature (                   -- what each one decided. One that approved does not count if their permission ends before it is published
  id bigint generated always as identity primary key, request bigint not null, position smallint not null, person text not null,
  as_key text not null,                    -- the permission with which they signed
  decision text not null check (decision in ('approve', 'send_back', 'reject')), reason text not null default '', at timestamptz not null default now(),
  foreign key (request, position) references signature_needed on delete cascade,
  check (decision = 'approve' or reason <> ''));
create index signature_by_request on signature (request);

create table change_told (                 -- who has to know about a published change without having signed it
  draft bigint not null references draft on delete cascade, person text not null,
  keys text[] not null,                    -- the permissions that make it theirs
  seen timestamptz,                        -- when they said that they had looked at it
  primary key (draft, person));
create index change_told_by_person on change_told (person) where seen is null;
