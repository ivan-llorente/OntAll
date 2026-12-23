-- depends: 0032.agent-cases

-- What somebody has stopped, because it was doing harm. It is not in the release: the chat looks at it in every turn, also in the conversations that were already open.
create table stop (
  id bigint generated always as identity primary key, company text not null,
  kind text not null check (kind in ('article', 'topic', 'product', 'reason', 'action')), card text not null,
  department text not null,                -- the one of the piece when it was stopped. The customers are passed to it
  markets text[] not null check (cardinality(markets) > 0),
  text_key text not null,                  -- the approved text that customers hear: handover, or stop_<card> if the piece has one prepared
  temporary jsonb,                         -- another text instead of that one, for some hours: {texts: {language: text}, by, signed_by, at, until}
  by text not null, at timestamptz not null default now(),
  reason text,                             -- it may be written later
  until timestamptz,                       -- when somebody wants to be told. It does not come back by itself
  taken_by text, taken_at timestamptz,     -- who said that they are looking at it. After some minutes without anybody, the deputies of the owner are told
  ended_at timestamptz, ended_by text[],   -- whoever asked and whoever signed
  solved_by_release bigint,                -- the release that put it right, if it ended with one. Not a reference: the history stays when it is deleted
  check ((ended_at is null) = (ended_by is null)));
create index stop_active on stop (company) where ended_at is null;
create index stop_by_piece on stop (company, kind, card);

-- What somebody asks for about a stop, and another person signs: to go on as it was, an earlier version at once, or a text for some hours.
create table stop_request (
  id bigint generated always as identity primary key, stop bigint not null references stop on delete cascade,
  what text not null check (what in ('resume', 'restore', 'temporary')),
  body jsonb not null default '{}',        -- resume: {}. restore: {version}. temporary: {texts, missing}
  reason text not null default '',         -- the cause and what has been put right
  asked_by text not null, at timestamptz not null default now(),
  decision text check (decision in ('signed', 'rejected', 'withdrawn', 'ended')),      -- ended: the stop ended in another way before anybody decided
  decided_by text, decided_at timestamptz, note text not null default '',
  release bigint,                          -- the one that restored the version
  check ((decision is null) = (decided_at is null)));
create unique index stop_request_waiting on stop_request (stop, what) where decided_at is null;

-- Who has to look at a version that was restored without the usual door.
create table stop_told (
  request bigint not null references stop_request on delete cascade, person text not null, seen timestamptz,
  primary key (request, person));

-- Whoever signs a change of a stopped piece says whether it solves what it was stopped for: {stop: true or false}. With one yes, and no no, the stop ends when it is published.
alter table signature add column solves jsonb not null default '{}';

-- The only publication that does not come from a draft that somebody signed: an earlier version of a stopped piece, that had been signed in its day.
alter table publication drop constraint publication_how_check;
alter table publication add constraint publication_how_check check (how in ('files', 'draft', 'terminal', 'restored', 'emergency'));
