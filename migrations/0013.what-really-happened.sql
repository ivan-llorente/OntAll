-- depends: 0012.draft-tests

-- An action is asked for and then read again in the company's system. Until it is read, nobody says that it is done.
-- state: asking, on its way (it is written down before asking, so that a server that dies halfway leaves a trace);
-- done, read again and as it was asked for; failed, read again and not so; unknown, there was no answer and it is still not known
alter table action_done add column state text not null default 'done' check (state in ('asking', 'done', 'failed', 'unknown'));
alter table action_done add column checked_at timestamptz;                  -- when it was last read
alter table action_done add column wanted jsonb not null default '{}';      -- what it should read afterwards: {datum: value}, or {datum: {"add": n}}
alter table action_done add column seen jsonb;                              -- what whoever confirmed it had in front of them: {"now": value}
alter table action_done add column next_check timestamptz;                  -- when it will be read again. Without one, a person has it, or it is known
create index action_not_known on action_done (space, target) where state in ('asking', 'unknown');
create index action_to_check on action_done (next_check) where state in ('asking', 'unknown');

-- What the simulated system has carried out. It answers by the key of the request, as a real one should. It goes with the action only so that
-- "Reset data" deletes both
create table system_change (key text primary key references action_done on delete cascade, at timestamptz not null default now());
