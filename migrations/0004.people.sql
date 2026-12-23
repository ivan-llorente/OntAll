-- depends: 0003.releases-to-test

-- Who uses the console, what each one may do, and what they did. Customers and the assistant never reach these tables.
create table person (
  company text not null, id text not null, name text not null, active boolean not null default true,
  human_agent text,                        -- the human agent of customer care that this person is, if any: human_agent.id in the company's space
  responsible text,                        -- who decides on their permissions: the id of a person, or a name if it is somebody who does not use the console
  primary key (company, id));

create table permission (                  -- an empty list means all of them
  id bigint generated always as identity primary key, company text not null, person text not null,
  key text not null check (key in ('owner', 'market', 'risk', 'quality', 'actions', 'access', 'audit', 'care',
                                   'on_call', 'second_signer', 'language_reviewer', 'supervisor')),
  departments text[] not null default '{}', markets text[] not null default '{}', kinds text[] not null default '{}', languages text[] not null default '{}',
  from_date date not null default current_date,
  until_date date,                         -- the last day it counts. Empty if it has no end
  given_by text not null,                  -- the id of a person, or load.py for the invented ones
  deputy_of text,                          -- the person they cover with this permission, if any
  foreign key (company, person) references person on delete cascade,
  foreign key (company, deputy_of) references person (company, id) on delete cascade);
create index permission_by_person on permission (company, person);

create table record (                      -- what was done from the console, by whom and about what. Only grows
  id bigint generated always as identity primary key, company text not null, at timestamptz not null default now(),
  person text not null, what text not null, about_kind text not null, about_id text not null, body jsonb not null default '{}');
create index record_by_person on record (company, person, id);
create index record_by_about on record (company, about_kind, about_id, id);

create function record_only_grows() returns trigger language plpgsql as $$
begin
  raise exception 'record only grows: its rows are not changed or deleted';
end $$;
create trigger record_only_grows before update or delete or truncate on record for each statement execute function record_only_grows();
