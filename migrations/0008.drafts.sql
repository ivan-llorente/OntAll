-- depends: 0007.seconds

-- Changes to the content that customers do not see yet. A draft is a set of edits on top of what is published.
create table draft (
  id bigint generated always as identity primary key, company text not null,
  title text not null, reason text not null default '',
  kind text not null, card text not null,  -- the piece it was opened for. It may have no edit yet
  author text,                             -- the id of a person. Empty if the AI wrote it from documents and nobody has edited it
  base_release bigint references release on delete set null,     -- the published one when it began
  revision int not null default 0,         -- goes up with each edit. Tests and signatures belong to one
  origin text not null default 'person' check (origin in ('person', 'ai', 'failure', 'report', 'version')),
  state text not null default 'open' check (state in ('open', 'in_review', 'returned', 'published', 'rejected', 'discarded')),
  updated_by text,                         -- who made the last edit
  created timestamptz not null default now(), updated timestamptz not null default now());
create index draft_by_company on draft (company, state, updated);

create table draft_edit (                  -- a piece as the draft leaves it
  draft bigint not null references draft on delete cascade, kind text not null, card text not null,
  op text not null check (op in ('put', 'remove')),
  body jsonb,                              -- the whole card as it will be, in the format of the files. Empty if it is removed
  before jsonb,                            -- the published one when the edit began, or when somebody settled a later change. Empty for a new piece
  by text not null, at timestamptz not null default now(),
  primary key (draft, kind, card), check ((op = 'put') = (body is not null)));
create index draft_edit_by_card on draft_edit (kind, card);

create table draft_author (                -- everybody who edited it, also if their edit was undone. None of them can sign it
  draft bigint not null references draft on delete cascade, person text not null, primary key (draft, person));

alter table release
  add column draft bigint references draft on delete set null,       -- the draft it was built to test, if any
  add column draft_revision int;                                     -- and which revision of it
create index release_by_draft on release (draft) where draft is not null;
