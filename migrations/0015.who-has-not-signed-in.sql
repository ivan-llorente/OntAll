-- depends: 0014.signatures

-- Urgent warnings, such as a theft, from whoever has not signed in: only to count them, so that one browser does not fill the team with cases.
-- `browser` is a random name that the page keeps in it. It says nothing of the person, and "Reset data" deletes it
create table urgent_warning (
  id bigint generated always as identity primary key, space text not null, browser text not null, conversation text not null references conversation on delete cascade, at timestamptz not null default now());
create index urgent_warning_by_browser on urgent_warning (space, browser, at);

-- A visitor may say that a reply is not right before choosing a country
alter table fault_report alter column market drop not null;
