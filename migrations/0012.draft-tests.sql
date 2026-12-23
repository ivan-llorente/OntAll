-- depends: 0011.customers-page

-- Whether a draft improves what is published: each test asks the same in both contents. Its phrases are in finding_run and finding_result.
create table draft_test (
  id bigint generated always as identity primary key, draft bigint not null references draft on delete cascade,
  revision int not null,                   -- of the draft when it began
  content text not null,                   -- a fingerprint of what the draft changes. The result counts while the draft says exactly this
  release bigint references release on delete set null, base_release bigint references release on delete set null,      -- the draft, and what was published
  release_label text not null, base_label text not null,       -- they stay when a release is deleted
  before_run bigint references finding_run on delete set null, after_run bigint references finding_run on delete set null,     -- empty if no phrase was needed
  provider text not null, model text not null, code text,      -- the version of the program, as in experiment
  started timestamptz not null default now(), finished timestamptz,
  used jsonb not null default '{}', cost double precision,     -- of its conversations. That of the phrases is in the runs
  scope jsonb not null,                    -- what it had to ask: topics, phrases, answers, and results wanted for a phrase that changes
  summary jsonb not null default '{}',     -- the figures at the end
  accepted_loss text, accepted_by text, accepted_at timestamptz);      -- why whoever wrote it goes on although something gets worse
create index draft_test_by_draft on draft_test (draft, id);
create index draft_test_by_content on draft_test (base_release, content);

create table draft_answer (                -- a whole conversation in each content, for each article and country where the text changes
  test bigint not null references draft_test on delete cascade, article text not null, market text not null,
  language text not null, asked text not null, department text not null,
  before jsonb, after jsonb,               -- {text, opened, to, language, error, at}. Empty if it has not been asked
  facts jsonb not null default '[]',       -- what code sees in the new answer: {kind, what}
  verdict text check (verdict in ('better', 'same', 'worse')), note text not null default '', by text, at timestamptz,      -- what a person thinks of it
  primary key (test, article, market));

create table draft_alternative (           -- version A of a topic, kept while version B is written in the draft itself
  draft bigint primary key references draft on delete cascade, card text not null,
  body jsonb not null, before jsonb,       -- as in draft_edit
  by text not null, at timestamptz not null default now());

alter table finding_result add column from_run bigint;       -- the earlier run that it was copied from, if it was not asked again. It cost nothing here
