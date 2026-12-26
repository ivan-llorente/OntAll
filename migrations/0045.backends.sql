-- depends: 0044.flows

-- What people decided about each version that a backend service published. Its artifacts are in files, and never change.
-- arrived: the service already runs it, and nobody has signed its cards. signed: its cards count. replaced: those of a later version count
create table backend_version (
  company text not null, backend text not null, version text not null, place bigint generated always as identity,      -- place: the order in which they arrived
  state text not null default 'arrived' check (state in ('arrived', 'signed', 'replaced')),
  answers jsonb not null default '{}',             -- what people answered to what the service does not say
  products jsonb not null default '{}',            -- which products each piece was opened to. A piece that is not here is open to none
  written_by text[] not null default '{}',         -- whoever answered or opened something: they cannot sign it
  cards jsonb,                                     -- the cards, as they were signed
  signed_by text, signed_at timestamptz, at timestamptz not null default now(),
  primary key (company, backend, version));
create unique index backend_version_signed on backend_version (company, backend) where state = 'signed';
