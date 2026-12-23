-- depends: 0007.seconds

-- The prepared questions, requests and conversations. They come from the files, and each change is a new version, so that a result
-- always says exactly what was asked and what was expected.
create table test_item (
  company text not null, id text not null, version int not null,
  kind text not null check (kind in ('questions', 'cases', 'conversations')),
  position int not null,                   -- the order in which they run
  body jsonb not null,                     -- as in the files, without its id
  origin text not null default 'files',    -- files, or where it was changed. What was changed elsewhere, the files do not overwrite
  state text not null default 'active' check (state in ('active', 'retired')),     -- a retired one does not run any more
  by text not null, at timestamptz not null default now(),
  current boolean not null default true,   -- the version that runs now
  primary key (company, id, version));
create unique index test_item_current on test_item (company, id) where current;

-- How many more times each failure is asked. 0 in the runs from before, which repeated nothing
alter table experiment add column repeat int not null default 0;

alter table experiment_result
  add column item text, add column item_version int,      -- which test, and the version that ran. Empty if it is not known
  add column market text, add column card text,           -- the card that holds the answer, the action or the rule expected
  add column expected_topic text, add column opened text[] not null default '{}',
  add column attempt int not null default 1,              -- the first one is the result. The others say whether it always happens
  add column outcome text check (outcome in ('pass', 'fail', 'error', 'not_checked')),      -- error: no answer came. not_checked: its card is not in the release
  drop constraint experiment_result_pkey,
  add primary key (experiment, position, attempt);

-- The earlier results, as far as they tell. Their problems are sentences, and the name of an exception is the only one that begins with a capital
update experiment_result set
  outcome = case when problems = '[]' then 'pass' when problems->>0 ~ '^[A-Z][A-Za-z0-9_]*: ' then 'error' else 'fail' end,
  opened = array(select e->>'topic' from jsonb_array_elements(trace) with ordinality t(e, n) where e->>'kind' = 'topic' and e->>'topic' is not null group by e->>'topic' order by min(n)),
  expected_topic = (select substring(p from '^opened .*, not (.*)$') from jsonb_array_elements_text(problems) p where p ~ '^opened .*, not ' limit 1);
alter table experiment_result alter column outcome set not null;
