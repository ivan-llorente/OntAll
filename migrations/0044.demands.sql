-- depends: 0043.copies-that-come-back

-- The areas of the company that ask something of the work that is built, such as Legal, and whom to ask in each one. They are not the departments that answer customers.
create table demand_area (
  company text not null,
  id text not null,
  name text not null,
  ask text,      -- the name of a person. Null: nobody has been named yet
  position int not null,
  primary key (company, id)
);

-- What the company asks of the work that is built. What each one says is in its versions, and none is deleted. The chat for customers never reads it.
create table demand (
  company text not null,
  id text not null,
  area text not null,
  position int not null,
  retired_on date,
  replaced_by text,      -- the demand that takes its place
  primary key (company, id),
  foreign key (company, area) references demand_area,
  foreign key (company, replaced_by) references demand deferrable initially deferred,
  check (replaced_by is null or retired_on is not null and replaced_by <> id)
);

-- What a demand says, each time that it was written. A published one never changes: the next one is another row.
create table demand_version (
  company text not null,
  demand text not null,
  version int not null check (version > 0),
  draft boolean not null default false,
  title text not null,             -- what it asks, in one sentence
  asks text not null,
  why text not null,
  applies_when text not null,
  since date not null,             -- the first day on which it applies
  written_on date not null,
  approved_by text,                -- null: it was loaded from a file, and nobody has approved it
  approved_at timestamptz,
  primary key (company, demand, version),
  foreign key (company, demand) references demand,
  check ((approved_by is null) = (approved_at is null)),
  check (not draft or approved_by is null)
);
