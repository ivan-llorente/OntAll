-- depends: 0022.failures

-- What to do when two documents do not agree, when a document changes, and when a change has to wait for its day.
create table clash (                       -- two passages, or a passage and what is published, that give another value for the same thing, country and time
  id bigint generated always as identity primary key, company text not null, topic text not null,
  question text not null,                  -- what somebody has to answer
  subject jsonb not null,                  -- {concept, field, countries, period: {from, until}}
  passages bigint[] not null default '{}', -- those of all its values
  values jsonb not null,                   -- [{value, text, passages, keys, sources, weight, published}]. keys: the source and the words of each passage, to know them again in another version. text: the whole sentence, if it is not only a value
  state text not null default 'open' check (state in ('open', 'asked', 'settled', 'noted')),      -- noted: only a "Signal only" source says it another way, so there is nothing to answer
  revision int not null default 0,         -- goes up with each answer, to notice when two people give it at once
  chosen int,                              -- which of the values
  lighter boolean not null default false,  -- a source with less weight was chosen, so Risk is told
  document bigint references source on delete set null,      -- the one that supports it then
  asked_to text, by text, at timestamptz,  -- who was asked, who answered or asked, and when
  created timestamptz not null default now(),
  check ((state = 'settled') = (chosen is not null)), check (state <> 'asked' or asked_to is not null));
create index clash_by_company on clash (company, topic);

create table clash_use (                   -- where a draft says it. Its pieces cannot be signed until somebody answers, and the answer is written there
  clash bigint not null references clash on delete cascade, draft bigint not null references draft on delete cascade,
  kind text not null, card text not null, field text not null, market text not null default '',      -- as in evidence
  template text not null,                  -- the sentence, with {clash 12} where the value goes
  passages bigint[] not null default '{}', -- those that prove the sentence, without those of each value
  primary key (clash, draft, kind, card, field, market, template));
create index clash_use_by_piece on clash_use (kind, card);
create index clash_use_by_draft on clash_use (draft);

create table clash_seen (clash bigint not null references clash on delete cascade, person text not null, revision int not null, at timestamptz not null default now(),      -- somebody of Risk has looked at that answer
  primary key (clash, person));

create table piece_opened (                -- the last time that each person opened a piece that the AI wrote, to say which ones they have not read before sending them
  draft bigint not null references draft on delete cascade, kind text not null, card text not null, person text not null, at timestamptz not null default now(),
  primary key (draft, kind, card, person));

create table proof_lost (                  -- a published sentence whose documents no longer prove it. It stays as it is until somebody decides
  id bigint generated always as identity primary key, company text not null, kind text not null, card text not null, field text not null, market text not null default '', text text not null,
  source bigint references source on delete cascade,
  why text not null check (why in ('removed', 'weight')),      -- the passage is no longer in the document, or the document does not rule any more
  since date not null default current_date,                    -- the day on which the document changes
  created timestamptz not null default now(),
  decision text check (decision in ('draft', 'nothing')), draft bigint references draft on delete set null, reason text not null default '', by text, at timestamptz);      -- empty until somebody decides
create unique index proof_lost_waiting on proof_lost (company, kind, card, field, market, text, why) where decision is null;

-- A change with a day: it is signed before, and published when the day begins in the time zone of the company
alter table draft add column publish_on date, drop constraint draft_state_check,
  add constraint draft_state_check check (state in ('open', 'in_review', 'returned', 'scheduled', 'published', 'rejected', 'discarded'));      -- scheduled: it has all its signatures and waits for its day
create index draft_scheduled on draft (publish_on) where state = 'scheduled';

alter table extraction add column version bigint references source_version on delete set null;      -- the version of a source because of which these pieces were done again. Empty in the others
