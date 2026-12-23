-- depends: 0005.finding-content

-- The changes of settings that people ask for in the console. The settings themselves, with their choices and starting values, are in
-- assistant/settings.py. The value in force is the one in the last active request with that key. A new change is a new request.
create table setting_request (             -- one or more changes, that are signed or rejected together
  id bigint generated always as identity primary key, company text not null, reason text not null,
  author text not null,                    -- the id of the person who asks for it
  state text not null default 'pending' check (state in ('pending', 'active', 'rejected', 'withdrawn')),
  signed_by text, signed_at timestamptz,   -- who approved or rejected it, and when. Empty if nobody has
  at timestamptz not null default now(),
  check (signed_by <> author),             -- nobody signs their own
  check (state <> 'active' or (signed_by is not null and signed_at is not null)));
create index setting_request_by_company on setting_request (company, state, id);

create table setting_change (              -- what each request changes. A key can only be in one pending request
  request bigint not null references setting_request on delete cascade, key text not null,
  before jsonb not null, after jsonb not null,
  primary key (request, key));
