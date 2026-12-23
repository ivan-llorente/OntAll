-- depends: 0033.stops

-- What the gate would have decided with the rules of a draft, in the decisions of the last days. `content` says of which text: with another one, it does not count.
create table replay (
  id bigint generated always as identity primary key, draft bigint not null references draft on delete cascade, revision int not null, content text not null,
  since timestamptz not null, until timestamptz not null,      -- of when the decisions are
  total int not null, same int not null, allowed int not null, refused int not null,
  other int not null,                      -- as allowed as before, but something else is asked for first
  unknown int not null,                    -- its values are not kept, so it cannot be checked. Never supposed
  more boolean not null default false,     -- there were more decisions, and only the last ones were looked at
  request bigint references signature_request on delete set null,      -- the one with which it was sent, if it was
  by text not null, at timestamptz not null default now(),
  check (total = same + allowed + refused + other + unknown));
create index replay_by_draft on replay (draft, id);

-- The decisions that change and that a person looks at one by one. An invented one is at the limit of what changes, for when there are few real ones.
create table replay_case (
  replay bigint not null references replay on delete cascade, n smallint not null,
  event bigint references event on delete set null, reference text,        -- the decision, and the number of its conversation. Its values stay in gate_value and go with them
  invented text,                           -- of an invented one, its values in words
  key text not null,                       -- which one it is, to keep its answer if it changes in the same way in a later replay
  way text not null check (way in ('allowed', 'refused', 'other')), before jsonb not null, after jsonb not null,      -- {result, rule, text}
  wanted boolean, by text, at timestamptz,        -- "It is what I wanted" or "It should not change", of whoever writes the change
  primary key (replay, n), check ((wanted is null) = (by is null)));
create index replay_case_by_event on replay_case (event);

-- The same question for whoever signs, who answers it for some cases before seeing the answers of whoever wrote the change
create table replay_check (
  replay bigint not null, n smallint not null, person text not null, wanted boolean not null, at timestamptz not null default now(),
  primary key (replay, n, person), foreign key (replay, n) references replay_case on delete cascade);

-- How a refusal sounds in the languages of the customers. It is a sample of a model: each conversation words it again.
create table rule_sound (
  id bigint generated always as identity primary key, company text not null, kind text not null, card text not null, draft bigint references draft on delete set null,
  text text not null, language text not null, said text not null,          -- what it says in English, and how it sounds
  provider text not null, model text not null, cost numeric, by text not null, at timestamptz not null default now(),
  reviewed_by text, reviewed_at timestamptz, check ((reviewed_by is null) = (reviewed_at is null)));
create index rule_sound_by_card on rule_sound (company, kind, card, language, id);
