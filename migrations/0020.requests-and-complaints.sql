-- depends: 0019.extractions

-- A request that the customer has in front of them and has not sent yet. Nobody of the staff sees it until they do
alter table support_case add column waiting boolean not null default false;

-- Formal complaints. `text` is what the customer wrote, letter for letter, and is never changed
create table complaint (
  id bigint generated always as identity (start with 1001) primary key,
  number text not null unique generated always as ('Q-' || id::text) stored,
  space text not null, customer text not null, market text not null, language text not null, text text not null,
  conversation text not null references conversation on delete cascade,
  about jsonb not null,                    -- the team and the topics that it is about, who to go to next and until when, and whether somebody reads its language
  due date,                                -- the last day to answer. Nothing if nobody has signed the rules of the country
  state text not null default 'received', at timestamptz not null default now());
create unique index complaint_once on complaint (conversation, md5(text));
create index complaint_by_space on complaint (space, state, due);
