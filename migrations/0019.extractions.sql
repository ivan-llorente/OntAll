-- depends: 0018.versions

-- Turning the passages of the documents into draft cards: what was understood of each passage, each run, and what proves each sentence.
create table extraction (                  -- one step of a run: reading the passages of some sources, or writing the pieces of one topic
  id bigint generated always as identity primary key, company text not null,
  run text not null,                       -- those that began together have the same one
  sources bigint[] not null default '{}',
  topic text,                              -- empty in the first step, that reads the passages to know what each one is about
  passages bigint[] not null default '{}', -- those that it had in front
  key text not null,                       -- of its passages, the model and the version of the program: with the same one the model is not called again
  state text not null default 'waiting' check (state in ('waiting', 'running', 'done', 'stopped', 'failed')),
  steps jsonb not null default '{}',       -- what came out of each step: found, replies (as the model gave them), pieces, refused, described
  error text,
  draft bigint references draft on delete set null,
  provider text not null, model text not null, used jsonb not null default '{}', cost double precision,
  by text not null, at timestamptz not null default now(), finished timestamptz);
create index extraction_by_company on extraction (company, id);
create index extraction_by_key on extraction (company, key);

create table passage_read (                -- what the model understood of a passage, checked by code. Only the last time
  passage bigint primary key references passage on delete cascade, extraction bigint references extraction on delete set null,
  key text not null,                       -- the model and the version of the program that read it
  knowledge boolean not null, why text not null default '',        -- why it is not knowledge
  kinds text[] not null default '{}', topics text[] not null default '{}', concepts text[] not null default '{}',
  markets text[] not null default '{}',    -- the only countries it speaks of. Empty: it is not of some countries only
  unsaid boolean not null default false,   -- it does not say for which countries it is
  internal text[] not null default '{}',   -- its sentences that customers must not know
  valid_from date, valid_until date,       -- if the passage itself says so
  subject text not null default '', at timestamptz not null default now());

create table evidence (                    -- the passages that prove each sentence that the AI wrote. It stays with the draft and, through it, with the release that published it
  id bigint generated always as identity primary key, draft bigint not null references draft on delete cascade,
  kind text not null, card text not null,  -- of a rule or an action that is only described, card is the one that it speaks of, or empty
  field text not null,                     -- terms.fee is a line of a map
  market text not null default '',         -- empty: the common text
  sentence int not null, text text not null,       -- which one, and as the AI wrote it: if somebody changes it, this no longer proves it
  passages bigint[] not null, original text not null default '');      -- the words of the documents, in their language
create index evidence_by_draft on evidence (draft, kind, card);
create index evidence_by_passage on evidence using gin (passages);

create table loose_passage (               -- what a person decided about a passage that no piece uses
  passage bigint primary key references passage on delete cascade, subject text not null default '',
  decision text not null check (decision in ('piece', 'existing', 'not_knowledge', 'asked', 'no_kind')),
  asked_to text, draft bigint references draft on delete set null,
  by text not null, at timestamptz not null default now(), check ((decision = 'asked') = (asked_to is not null)));
