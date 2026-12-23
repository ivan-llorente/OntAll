-- depends: 0002.experiments

-- A release can be built and tested before customers get it. Only the active one reaches them.
alter table release
  add column origin text not null default 'files' check (origin in ('files', 'draft')),    -- the files in knowledge/, or a draft written in the console
  add column parent bigint references release on delete set null,                           -- the release it was made from, if any
  add column activated timestamptz;                                                        -- the last time it was published. Empty if customers never had it
update release set activated = loaded where active;     -- of the others, nobody noted whether they were ever published
