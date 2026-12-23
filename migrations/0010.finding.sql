-- depends: 0009.results-to-trust

-- Whether the assistant opens the right topic: what is asked, each run with the real model, and which topics it opened.
create table phrase (                      -- what a customer would say, and what it should open
  id bigint generated always as identity primary key, company text not null,
  topic text not null,                     -- the topic it was written for. If there is an article, what counts is the topic of the article in the release tested
  article text,                            -- the article that should answer, if somebody said it
  market text not null, language text not null, text text not null,
  origin text not null check (origin in ('person', 'ai', 'question')),        -- question: one of the prepared tests of the company
  state text not null default 'kept' check (state in ('suggested', 'kept', 'removed')),      -- only the kept ones are tested and counted
  by text,                                 -- the person who wrote it or last decided on it. Empty if nobody has: it came in by itself
  at timestamptz not null default now());
create index phrase_by_company on phrase (company, state, topic);
create unique index phrase_once on phrase (company, market, language, lower(text)) where state <> 'removed';

create table finding_run (                 -- one run over many phrases
  id bigint generated always as identity primary key, company text not null,
  release bigint references release on delete set null, release_label text not null,       -- the label stays when a test release is deleted
  draft bigint references draft on delete set null, revision int,                          -- if it was the release of a draft, and of which revision
  scope jsonb not null default '{}',       -- {"department": id}, {"topic": id}, or empty for all
  provider text not null, model text not null,
  code text,                               -- the version of the program, as in experiment
  started timestamptz not null default now(), finished timestamptz,
  planned int not null, used jsonb not null default '{}', cost double precision);
create index finding_run_by_release on finding_run (release, model);

create table finding_result (
  run bigint not null references finding_run on delete cascade, phrase bigint not null references phrase, attempt int not null default 1,
  text text not null, expected text not null,      -- as they were then: a later correction does not rewrite what happened
  opened text[] not null default '{}',     -- the topics of the first turn that asked for any. Empty if it asked for none
  calls int not null default 0,            -- to the model
  error text,                              -- what failed in the provider or in the program. Then it says nothing about the content
  at timestamptz not null default now(),
  primary key (run, phrase, attempt));
create index finding_result_by_phrase on finding_result (phrase);

create table finding_seen (                -- what the assistant had to choose with, as fingerprints, to recognise the same text in another release
  run bigint not null references finding_run on delete cascade, topic text not null, market text not null,
  line text not null, map text not null,   -- of the topic's line, and of the whole map of that market
  primary key (run, topic, market));
create index finding_seen_by_line on finding_seen (topic, market, line);
