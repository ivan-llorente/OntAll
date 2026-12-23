-- depends: 0028.full-check

-- What code sees in the content that could be better, worked out once for each published release, without a model. A person decides.
create table suggestion_run (              -- the releases already looked at. One that is not here is still waiting for it
  release bigint primary key references release on delete cascade,
  company text not null, at timestamptz not null default now(), seconds double precision not null);

create table suggestion (
  id bigint generated always as identity primary key, company text not null,
  release bigint not null references release on delete cascade,
  rule text not null,                      -- which one of desk/suggesting.py
  pieces jsonb not null,                   -- [{kind, id}]: what it is about, first what would be changed
  found jsonb not null,                    -- what it says to people, in words, and what it saw
  affects int not null,                    -- how many articles it touches: the order of the list
  mark text not null,                      -- a fingerprint of the rule and of what it read in those pieces. The same one in a later release is the same suggestion
  state text not null default 'open' check (state in ('open', 'later', 'fine')),      -- later: "Not now". Fine: "It is fine as it is"
  reason text not null default '', by text, at timestamptz);      -- of whoever set it aside. A later release takes them from the one with the same mark
create index suggestion_by_release on suggestion (release, state);
create index suggestion_by_mark on suggestion (company, mark, id desc);
create index suggestion_by_piece on suggestion using gin (pieces jsonb_path_ops);

create table twin (                        -- two articles that somebody keeps apart on purpose, and that have to go on giving the same figures
  company text not null, article_a text not null, article_b text not null, by text not null, at timestamptz not null default now(),
  differ jsonb not null default '{}',      -- {country: [figures that only the first one gives, those that only the second one gives]}, how many when they were linked: nobody is warned about those
  primary key (company, article_a, article_b), check (article_a < article_b));
