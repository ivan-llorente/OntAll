-- depends: 0014.signatures

-- The documents of the company, read into passages. The assistant never searches in them: they are what the cards will be written from.
create table source (
  id bigint generated always as identity primary key, company text not null, department text not null,
  name text not null, kind text not null,  -- the type of its last file: pdf, md...
  weight text check (weight in ('rules', 'helps', 'signal')),      -- how much it weighs. Empty until somebody of its department says it, and then it cannot be used
  markets text[] not null default '{}',    -- the countries where it applies. Empty: all of them
  language text not null,
  internal boolean not null default false, -- it has things that customers must not know: only people with a permission in its department read it
  state text not null default 'in_use' check (state in ('in_use', 'stopped')),
  revision int not null default 1,         -- goes up with each change, to notice when two people change it at once
  by text not null,                        -- who added it: the id of a person, or load.py
  created timestamptz not null default now(), updated timestamptz not null default now());
create index source_by_company on source (company, department);

create table source_version (              -- each file loaded. The earlier ones stay
  id bigint generated always as identity primary key, source bigint not null references source on delete cascade, number int not null,
  file_name text,                          -- empty if the text was pasted
  sha256 text not null,                    -- of the file as it came, to recognise it
  valid_from date, valid_until date,       -- the days when it counts, both included. Empty if it does not say
  replaces bigint references source on delete set null,       -- another source that no longer counts from the day this one does
  customer_data boolean not null default false,               -- it had customers' data: its passages have marks instead, the file is not kept, and it can only be a signal
  pages int, unread int[] not null default '{}',              -- how many it has, if it has pages, and those without text
  notices text[] not null default '{}',    -- what was left out when reading it
  bytes int not null, by text not null, added timestamptz not null default now(),
  unique (source, number), check (valid_until >= valid_from));
create index source_version_by_file on source_version (sha256);

create table source_file (                 -- the file as it came. Not there if it had customers' data
  version bigint primary key references source_version on delete cascade, body bytea not null);

create table passage (                     -- a paragraph, a row with its headings, a note... in the words of the document
  id bigint generated always as identity primary key, source_version bigint not null references source_version on delete cascade, position int not null,
  kind text not null check (kind in ('paragraph', 'row', 'heading', 'note', 'message')),
  text text not null,
  cells jsonb,                             -- of a row: [[heading, value]]
  place jsonb not null,                    -- where it is: page, sheet, section, line, row, paragraph, author, minute
  notes int[] not null default '{}',       -- the positions of the notes that it calls
  language text not null,
  hash text not null,                      -- of its words, to compare two versions
  unique (source_version, position));
