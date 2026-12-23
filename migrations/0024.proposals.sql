-- depends: 0023.clashes-and-changes

-- What somebody asked the AI to change in a piece, in their own words, what it proposed and what became of it. A proposal touches nothing until a person uses it.
create table proposal (
  id bigint generated always as identity primary key, draft bigint not null references draft on delete cascade,
  kind text not null, card text not null,  -- the piece that it would change. If the change was asked for in an article, it may be its topic
  what text not null,                      -- which of the suggested requests it was: find, first, country, shorter or clearer. Or own, in their words
  market text,                             -- the country, if the request was about one
  request text not null,                   -- as the model got it
  result jsonb not null,                   -- {kind: proposal, options, gap, no_change or failed, why, before, options}. Each option has its changes and the whole piece as it would be
  checks jsonb not null default '[]',      -- for each option, what code saw in it: {gaps, lost, facts}
  provider text not null, model text not null, used jsonb not null default '{}', cost double precision,      -- of the call. Nothing in one with apart_of
  by text not null, at timestamptz not null default now(),
  apart_of bigint references proposal on delete cascade,       -- nobody asked for this change: it came with that other one and is offered separately
  fate text check (fate in ('used', 'adjusted', 'discarded', 'replaced', 'failed')),      -- empty while it waits. Adjusted: used to go on writing on it. Replaced: they asked again
  option int,                              -- the one that was used, from 0
  ended_by text, ended_at timestamptz);
create index proposal_by_piece on proposal (draft, kind, card);
