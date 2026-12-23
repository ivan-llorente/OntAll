-- depends: 0035.supervisors-shift

-- What the chat does by itself in each country. It is not in the release: it changes without publishing any content, and the gate reads it before each action.
-- It can only take away from what the level of the action allows. An action without a row is off.
create table autonomy (
  company text not null, action text not null, market text not null,
  state text not null check (state in ('off', 'person', 'shadow', 'chat')),
  share smallint not null default 100 check (share between 1 and 100),      -- of chat: the part of the customers that has it. The rest have it as with a person
  reason text not null default '',         -- why it is off, or why it went back
  plan bigint, phase smallint,             -- the approved plan that it follows, and in which of its phases it is, from 0
  since timestamptz not null default now(), by text not null,
  primary key (company, action, market), check (state = 'chat' or share = 100), check ((plan is null) = (phase is null)));

-- By which phases it grows, how many cases each one needs and what stops it. Another person signs it, and it is never edited: a change is another plan.
create table autonomy_plan (
  id bigint generated always as identity primary key, company text not null, action text not null, market text not null,
  phases jsonb not null,                   -- [{state, share, cases, days}], from less to more. The cases and days are those needed to leave it
  stop_when jsonb not null,                -- {not_applied, complaints, corrected}: the most that there can be of each
  needed jsonb not null,                   -- which permissions sign each position, as the setting said when it was asked for
  state text not null default 'pending' check (state in ('pending', 'active', 'rejected', 'withdrawn', 'replaced')),
  author text not null, reason text not null, at timestamptz not null default now(),
  decided_by text, decided_at timestamptz, why_not text not null default '',
  check (decided_by is distinct from author or state not in ('active', 'rejected')));
create unique index autonomy_plan_pending on autonomy_plan (company, action, market) where state = 'pending';
create unique index autonomy_plan_active on autonomy_plan (company, action, market) where state = 'active';
alter table autonomy add foreign key (plan) references autonomy_plan;

create table plan_signature (
  plan bigint not null references autonomy_plan on delete cascade, position smallint not null, person text not null, as_key text not null, at timestamptz not null default now(),
  primary key (plan, position), unique (plan, person));

-- In shadow, what the chat would have asked for, to compare it with what the person did. Neither the customer, nor the assistant, nor that person sees it.
create table shadow_proposal (
  id bigint generated always as identity primary key, space text not null, conversation text not null references conversation on delete cascade,
  action text not null, market text not null, target text not null, parameters jsonb not null, at timestamptz not null default now(),
  outcome text check (outcome in ('same', 'different', 'not_comparable')), settled timestamptz,      -- empty while nobody has finished with it
  unique (conversation, action, target), check ((outcome is null) = (settled is null)));
create index shadow_proposal_by_place on shadow_proposal (space, action, market, at);
create index shadow_proposal_waiting on shadow_proposal (id) where outcome is null;

-- The rows that a release needs. The first time that a company publishes, everything is as its level says. An action that comes later, or that reaches another country, begins off.
create function save_autonomy(company_ text, release_ bigint, first_ boolean) returns void language sql as $$
  insert into autonomy (company, action, market, state, reason, by)
  select company_, s.id, m.id, case when not first_ then 'off' when l.body->'levels'->coalesce(s.body->'by_market'->m.id->>'level', s.body->>'level')->>'customer' = 'person' then 'person' else 'chat' end,
         case when first_ then '' else 'It is a new action, and nobody has decided yet what the chat does with it.' end, 'load.py'
  from source_card s join document l on l.release = s.release and l.name = 'model' join document i on i.release = s.release and i.name = 'company' cross join lateral jsonb_object_keys(i.body->'markets') m(id)
  where s.release = release_ and s.kind = 'action' and coalesce(s.body->>'only', '') <> 'agent' and (s.body->'markets' is null or s.body->'markets' ? m.id)
  on conflict do nothing
$$;
select save_autonomy(company, id, true) from release where active;
