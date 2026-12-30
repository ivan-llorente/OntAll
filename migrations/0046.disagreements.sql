-- depends: 0045.backends

-- What somebody writes in a draft against another piece: what the AI read of the two, and what a person answered. What code sees by itself is not kept: it is worked out each time.
create table disagreement (
  draft bigint not null references draft on delete cascade, card text not null,      -- the article that is being written
  other_kind text not null, other_card text not null,
  print text, label text check (label in ('version', 'duplicate', 'datum', 'nothing')),      -- of what the AI read, both texts whole: if one changes, it has to read them again. What it says that they are to each other
  said text not null default '', published text not null default '', why text not null default '',      -- the sentence of each one, as they are written, and its reason
  state text not null default 'open' check (state in ('open', 'asked', 'answered')),
  answer text check (answer in ('published', 'version', 'both', 'right')), reason text not null default '',
  about jsonb,                                 -- {said, published}: the two sentences that were answered or asked about. If one changes, the answer does not count any more
  by text, at timestamptz,
  asked jsonb,                                 -- {role, department, market}: whom it was asked. Never a person
  reply jsonb,                                 -- {answer, reason, by, at}: what the owner said. It changes nothing: whoever writes decides
  was jsonb,                                   -- {mine, other}: the two texts before one became the new version of the other, to go back
  primary key (draft, card, other_kind, other_card));
create index disagreement_asked on disagreement (draft) where state = 'asked';

-- Each time that the AI looked for what does not agree with an article of a draft, and what it cost
create table disagreement_look (
  id bigint generated always as identity primary key, draft bigint not null references draft on delete cascade, card text not null,
  print text not null,                         -- of all that it could have read then. While it is the same, there is nothing to look at again
  pieces int not null, failed boolean not null default false,
  provider text not null, model text not null, used jsonb not null default '{}', cost double precision, by text not null, at timestamptz not null default now());
create index disagreement_look_by_piece on disagreement_look (draft, card, print);
