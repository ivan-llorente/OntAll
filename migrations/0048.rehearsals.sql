-- depends: 0047.departments-of-people

-- A draft tried with invented customers before it is signed. What they have to be told comes from the source, never from the draft.
create table rehearsal_facts (             -- what the source of an article says, sentence by sentence, checked by code. Only the last reading
  draft bigint not null references draft on delete cascade, card text not null,
  print text not null,                     -- of the text of the source and of the model that read it. If they change, it is read again
  facts jsonb not null,                    -- [{says, quote, kind, country}]
  dropped int not null default 0,          -- those that the model said and the source does not
  at timestamptz not null default now(), primary key (draft, card));

create table rehearsal (                   -- an invented customer of a draft, and what a person has said of its failure
  id bigint generated always as identity primary key, draft bigint not null references draft on delete cascade, card text not null,
  key text not null,                       -- of the article, the words of the source and the country
  situation jsonb not null,                -- {fact, market, language, way}: code writes it
  customer jsonb not null,                 -- {asks, wants, hides, opens}: the model gives it a voice
  answer text check (answer in ('mistaken', 'accept', 'asked')), reason text not null default '', by text, at timestamptz,
  answered text,                           -- the text of the draft and its source when it was answered. If they change, the answer does not count, except that the customer is mistaken
  reply jsonb,                             -- what the owner answered: {by, text, at}
  unique (draft, card, key));

create table rehearsal_run (
  id bigint generated always as identity primary key, draft bigint not null references draft on delete cascade, revision int not null,
  round text not null check (round in ('short', 'full')), by text not null,
  itself boolean not null default false,   -- nobody pressed a button
  sends jsonb,                             -- the request for a signature to send at the end, if all goes well
  provider text not null, model text not null, code text not null, release bigint references release on delete set null,
  planned int not null default 0, done int not null default 0, used jsonb not null default '{}', cost double precision,
  allowed boolean not null default false,  -- somebody said that it may go over the limit of the draft
  over double precision,                   -- it stopped because it would cost this, over the limit
  stuck text,                              -- why it did not finish, or why the request was not sent
  asked timestamptz not null default now(), started timestamptz, finished timestamptz);
create index rehearsal_run_by_draft on rehearsal_run (draft, id);

create table rehearsal_talk (              -- one conversation of one of them with the real assistant, that has the draft in front
  id bigint generated always as identity primary key, rehearsal bigint not null references rehearsal on delete cascade, run bigint not null references rehearsal_run on delete cascade,
  print text not null,                     -- of all that it depends on. The result counts while it is the same
  state text not null check (state in ('fine', 'wrong', 'handed', 'not_raised', 'error')),
  said jsonb not null default '[]',        -- [[who, text]]
  problems jsonb not null default '[]',    -- [{kind, what, why}]
  place text,                              -- where it broke: topic, content or reply
  at timestamptz not null default now());
create index rehearsal_talk_by_customer on rehearsal_talk (rehearsal, print);

create table rehearsal_confirmed (         -- an article without a source that can be read: somebody has looked at its figures and conditions
  draft bigint not null references draft on delete cascade, card text not null, sentences jsonb not null, by text not null, at timestamptz not null default now(), primary key (draft, card));

alter table signature_request add rehearsal jsonb;      -- what the invented customers had got when it was sent, for whoever signs
