-- depends: 0025.settings-screen

-- Correcting a test. A version may wait until somebody else accepts it: meanwhile it is not the one that runs, and if it is refused it never was.
alter table test_item
  add column examples jsonb not null default '[]',      -- replies that it must accept and refuse: {text, good}. Whoever writes the test says which are which
  add column why text not null default '', add column source text not null default '',      -- the source, if it changes the fact that the test asks for
  add column changes text check (changes in ('form', 'fact', 'new', 'withdrawal')),         -- what it does to the version before it. Empty if it comes from the files
  add column signed_by text, add column signed_at timestamptz, add column answer text not null default '',      -- who accepted or refused it, and why it was refused
  drop constraint test_item_state_check,
  add constraint test_item_state_check check (state in ('active', 'retired', 'proposed', 'refused', 'dropped')),      -- dropped: whoever wrote it took it back, or another version came first
  add constraint test_item_waiting_check check (not current or state in ('active', 'retired'));
create unique index test_item_waiting on test_item (company, id) where state = 'proposed';
