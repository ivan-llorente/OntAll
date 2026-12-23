-- depends: 0016.who-has-not-signed-in

-- The inbox and the review of a proposal: what proves it, how long somebody had it open, and what was decided about what customers report.
create table review_opened (               -- the first time that each person who can sign a request had it in front of them
  request bigint not null references signature_request on delete cascade, person text not null, at timestamptz not null default now(),
  primary key (request, person));

alter table signature
  add column opened timestamptz,           -- when they opened it, to know later which signatures were too quick. Empty if they decided without opening the page
  add column evidence jsonb;               -- in high risk, what they said that proves a sentence: {kind, card, field, n, text, answer: a source, or null for "Nothing sufficient"}

create table fault_decision (              -- what was decided about a report, for each piece that the reply used
  report bigint not null references fault_report on delete cascade,
  kind text not null, card text not null,  -- both empty if the reply used no piece
  decision text not null check (decision in ('draft', 'nothing')),
  draft bigint references draft on delete set null, reason text not null default '',
  by text not null, at timestamptz not null default now(),
  primary key (report, kind, card), check (decision = 'draft' or reason <> ''));
