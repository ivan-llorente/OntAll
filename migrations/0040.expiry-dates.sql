-- depends: 0039.second-signature

-- Before which day somebody has to look again at what a piece says. It is not in its text, so a new date makes no version and no release.
-- The last row of a piece and a place is the one in force, whatever its version: a typo that is corrected without a date keeps the one that there was.
create table review_date (
  id bigint generated always as identity primary key, company text not null, kind text not null, card text not null,
  version int not null,                    -- the version in use when it was given
  market text not null default '',         -- the country, if it is for its own text. Empty: for the common one
  review_by date not null,                 -- it expires when this day begins, in the time zone of the company
  checked_against text not null default '',      -- what the text was compared with, if it was said to be still correct
  draft bigint references draft on delete cascade,      -- the change with which it was signed. Empty: "Still correct"
  by text not null, at timestamptz not null default now());
create index review_date_by_piece on review_date (company, kind, card, market, id);

-- The notices before that day, for each person. The next one takes the place of the one before.
create table review_notice (
  review_date bigint not null references review_date on delete cascade, days int not null, person text not null,
  at timestamptz not null, seen timestamptz,
  primary key (review_date, days, person));

-- The dates that whoever approves a change gives to what it says: {"article/vela-fee": {"": "2027-06-23", "PT": "2027-03-01"}}
alter table signature add column review_by jsonb not null default '{}';

-- What expires is stopped as what somebody stops, with by = 'expired'. Nobody can stop by hand a policy or a service, but what they say does expire
alter table stop drop constraint stop_kind_check;
alter table stop add constraint stop_kind_check check (kind in ('article', 'topic', 'product', 'reason', 'action') or by = 'expired' and kind in ('service', 'policy'));
