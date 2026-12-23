-- The tables as they were before migrations came in. Everything here says "if not exists", so that a database made
-- with the earlier versions takes it without losing anything. The next ones do not need to.

-- Knowledge. A release never changes once loaded: a new load is a new release, so it can be undone.
create table if not exists release (
  id bigint generated always as identity primary key,
  company text not null, loaded timestamptz not null default now(), note text not null default '', active boolean not null default false);
create unique index if not exists one_active_release on release (company) where active;

create table if not exists document (       -- company, languages, model and effects, as they are
  release bigint not null references release on delete cascade, name text not null, body jsonb not null, primary key (release, name));

create table if not exists source_card (    -- the card as written, with all its markets
  release bigint not null references release on delete cascade, kind text not null, id text not null,
  department text not null, body jsonb not null, position int not null default 0, primary key (release, kind, id));
alter table source_card add column if not exists position int not null default 0;    -- databases made before this column

create table if not exists card (           -- the card as one assistant sees it in one market; internal content is not in the customer's rows
  release bigint not null references release on delete cascade, market text not null, assistant text not null, kind text not null, id text not null,
  department text not null, topic text, concepts text[] not null default '{}', body jsonb not null, words tsvector,
  primary key (release, market, assistant, kind, id));
create index if not exists card_by_topic on card (release, market, assistant, topic) where kind = 'article';
create index if not exists topic_words on card using gin (words) where kind = 'topic';

-- Live data. A space is one company's data; the evaluation gives each conversation its own.
create table if not exists thing (
  space text not null, kind text not null, id text not null, owner text not null, body jsonb not null, primary key (space, kind, id));
create index if not exists thing_by_owner on thing (space, owner);
create table if not exists human_agent (space text not null, id text not null, body jsonb not null, primary key (space, id));

create table if not exists conversation (
  id text primary key, space text not null, release bigint not null references release, started timestamptz not null default now(),
  session jsonb not null, pending jsonb, case_id text, busy_until timestamptz);
create table if not exists snapshot (key text primary key, data bytea not null);     -- what Strands saves of each conversation
create table if not exists action_done (    -- the key stops the same action from running twice
  key text primary key, space text not null, conversation text not null, at timestamptz not null default now(),
  action text not null, target text not null, parameters jsonb not null, result jsonb);
create table if not exists to_sign (
  key text primary key, space text not null, at timestamptz not null default now(), action text not null, target text not null, parameters jsonb not null);
create table if not exists support_case (
  id text primary key, space text not null, conversation text not null, same text not null, at timestamptz not null default now(), body jsonb not null,
  unique (conversation, same));
create table if not exists event (
  id bigint generated always as identity primary key, space text not null, conversation text not null, at timestamptz not null default now(), body jsonb not null);
create index if not exists event_by_conversation on event (conversation, id);

-- The database itself hides other customers: this role only reaches the rows of the customer of the conversation.
do $$ begin
  create role assistant_customer nologin;
exception when duplicate_object or unique_violation then null; end $$;
do $$ begin
  if not pg_has_role(current_user, 'assistant_customer', 'member') then execute format('grant assistant_customer to %I', current_user); end if;
end $$;
grant select, update on thing to assistant_customer;
alter table thing enable row level security;
drop policy if exists own_things on thing;
create policy own_things on thing to assistant_customer
  using (space = current_setting('app.space', true) and owner = current_setting('app.customer', true));
