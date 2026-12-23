-- depends: 0030.conversation-trace

-- A country has its own text and the original changes: nothing changes there by itself, and its reviewer has to know. One row for each time that somebody has to look.
create table variant_review (
  id bigint generated always as identity primary key, company text not null,
  kind text not null, card text not null, market text not null,
  began_version int not null,              -- the version of the piece whose original was the one that the country's text went with
  original_version int not null,           -- the last one, with the original as it is now. If it changes again while this waits, only this moves
  since timestamptz not null default now(),        -- when the first of those changes was published
  publication bigint not null references publication on delete cascade,        -- the last one that touched this row
  state text not null default 'pending' check (state in ('pending', 'decided', 'not_applicable')),        -- not_applicable: the original is again as it was, or the piece was removed
  decision text check (decision in ('keep', 'combine', 'adopt', 'not_here')),      -- what became of the country's text: it stays, it changes, it takes the original, or the piece is not offered there any more
  draft bigint references draft on delete set null,        -- the one that changed the country's text. Empty for keep
  by text, at timestamptz,                 -- who decided. Nobody, if it came from the files
  check ((state = 'decided') = (decision is not null)));
create unique index variant_review_waiting on variant_review (company, kind, card, market) where state = 'pending';
create index variant_review_by_country on variant_review (company, market, id);

-- "Publish with the original": the change of a country waits for the draft that changes the original, and that one for it. Both reach customers in the same release
alter table draft add column with_draft bigint references draft on delete set null, add constraint draft_not_with_itself check (with_draft <> id);
create index draft_with on draft (with_draft) where with_draft is not null;
