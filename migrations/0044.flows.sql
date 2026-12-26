-- depends: 0043.copies-that-come-back

-- OntAll Flows. A case of the work of operations. What it is about and what is known of it are in `facts`, with the names that its card gives them.
-- working: the program can go on. person: somebody has to do the next step. signature: somebody else has to sign it. identity: the customer has to prove who they are.
-- waiting: somebody outside was asked something. stuck: no rule lets anybody go on, or something is missing. finished: it got to its goal. closed: a person ended it by hand
create table flow_case (
  id text primary key, company text not null, flow text not null, market text not null, started_by text not null, by text,      -- started_by: operator, customer or schedule. by: the person, if there was one
  customer text,                           -- none if there is no customer, or nobody knows yet who it is
  verification text not null default 'none' check (verification in ('none', 'basic', 'strong')),
  facts jsonb not null, took_part text[] not null default '{}',
  state text not null default 'working' check (state in ('working', 'person', 'signature', 'identity', 'waiting', 'stuck', 'finished', 'closed')),
  now jsonb not null default '{}',         -- what it waits for, by its state
  at timestamptz not null default now(), changed timestamptz not null default now());
create index flow_case_by_company on flow_case (company, changed desc);

-- Each thing that happened in a case of a flow: who did it, and what
create table flow_step (
  id bigint generated always as identity primary key, case_id text not null references flow_case on delete cascade,
  actor text not null check (actor in ('model', 'code', 'person', 'data')), by text, action text, says text not null, at timestamptz not null default now());
create index flow_step_by_case on flow_step (case_id, id);

-- What the simulated systems of the flows have done. The key is that of the request, so the same one is done only once
create table flow_effect (
  key text primary key, case_id text not null references flow_case on delete cascade, operation text not null, told jsonb not null, at timestamptz not null default now());
create index flow_effect_by_case on flow_effect (case_id, at);
