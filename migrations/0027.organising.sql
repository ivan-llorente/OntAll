-- depends: 0025.settings-screen

-- What somebody did in a draft to change how the content is organised. Each one is several ordinary edits (draft_edit) that are undone together.
create table draft_step (
  id bigint generated always as identity primary key, draft bigint not null references draft on delete cascade,
  kind text not null check (kind in ('move', 'split', 'join', 'own_answer')),
  body jsonb not null,                     -- {says: the sentence for people, pieces: [{kind, card, was, made}], tests: {items, phrases}: {id: [the article it had, the one it has now]}, unsure: tests that nobody has placed, lost: what is removed}.
                                           -- was and made: the edit that there was before and the one that it left, or null. A joined article also has gone and into, and a split one, from and made
  by text not null, at timestamptz not null default now());
create index draft_step_by_draft on draft_step (draft, id);
comment on column proposal.what is 'which of the suggested requests it was: find, first, country, shorter or clearer. Own, in their words. Split, how to divide an article in two: its result is not a text';
