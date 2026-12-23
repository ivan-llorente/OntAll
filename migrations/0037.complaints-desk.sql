-- depends: 0035.supervisors-shift

-- What the complaints desk does with each complaint. Who has it, and since when it is late, is in its case: support_case. `text`, what the customer wrote, is still never changed
alter table complaint add column case_id text unique references support_case on delete set null,
  add column translation jsonb,            -- the same in the language of whoever looks into it, made by the AI: {language, text}
  add column outcome text check (outcome in ('right', 'in_part', 'not_right')),
  add column outcome_why text,             -- why, for the staff. The customer never gets it
  add column done text check (done in ('nothing', 'explain', 'correct', 'report')),      -- what is done about it
  add column decided_by text,
  add column answer jsonb,                 -- as the customer reads it, with where to go next: {text, language, original, written_in, next}. Nothing until it is sent
  add column answered_at timestamptz,
  add column waiting_since timestamptz,    -- since when the customer has to answer something, while they do
  add check (state in ('received', 'looking', 'waiting_customer', 'answered', 'closed')),
  add check ((answer is not null) = (state in ('answered', 'closed')) and (answered_at is not null) = (answer is not null)),
  add check (answer is null or outcome is not null),
  add check ((waiting_since is not null) = (state = 'waiting_customer'));
update complaint q set case_id = s.id from support_case s where s.kind = 'complaint' and s.conversation = q.conversation and s.body #>> '{complaint,number}' = q.number;
update complaint q set state = 'looking' from support_case s where s.id = q.case_id and s.assigned is not null;

-- What whoever looks into a complaint writes down. Internal
create table complaint_note (
  id bigint generated always as identity primary key, complaint bigint not null references complaint on delete cascade,
  by text not null, text text not null, at timestamptz not null default now());
create index complaint_note_by_complaint on complaint_note (complaint, id);

-- An answer in a language that nobody of the team speaks, for a language reviewer to read it before it is sent. It counts for those texts and no others
create table complaint_reading (
  id bigint generated always as identity primary key, complaint bigint not null references complaint on delete cascade,
  text text not null, language text not null,             -- what the customer would read
  original text, written_in text,                         -- what it was translated from, if it was
  asked_by text not null, at timestamptz not null default now(),
  read_by text, read_at timestamptz, good boolean, note text not null default '',
  check (read_by is distinct from asked_by), check ((read_by is null) = (good is null)));
create index complaint_reading_by_complaint on complaint_reading (complaint, id);
