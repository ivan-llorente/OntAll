-- depends: 0038.complaints-desk

-- An action of a person on a customer's data that somebody else has to sign: for that action, that thing, those values and until `expires`, and once.
-- asked: it waits for a signature. more: whoever signs has asked for more proof, so the clock is stopped. signed: it was signed, and the action went on its way.
-- expired: the time passed, or something of the customer's changed. withdrawn: it was asked for again, or the case has somebody else or is closed
create table second_signature (
  id bigint generated always as identity primary key, case_id text not null references support_case on delete cascade,
  prepared bigint not null references case_action on delete cascade,      -- what is done when it is signed. Its key is that of the change, so it runs only once
  action text not null, target text not null, parameters jsonb not null,
  reason text not null, proof text[] not null,       -- why, and which of the facts prove it, for whoever asks. Nobody who may sign gets it before answering
  fingerprint jsonb not null,              -- a mark of each thing of the customer when it was asked for: {"kind/id": mark}
  asked_by text not null, at timestamptz not null default now(), minutes int not null,
  state text not null default 'asked' check (state in ('asked', 'more', 'signed', 'refused', 'expired', 'withdrawn')),
  expires timestamptz,                     -- without one while more proof is asked for
  time_left interval,                      -- and then, what there was left
  answers jsonb not null default '{}',     -- what each person says that proves it: {person: {id, says, at}}
  opened jsonb not null default '{}',      -- when each person who may sign had it in front of them: {person: moment}
  talk jsonb not null default '[]',        -- the proof that was asked for, and what was answered: [{by, asks} or {by, answers}]
  signed_by text, decided_at timestamptz,  -- who signed it or refused it
  why text not null default '',            -- why it was refused or it expired
  key text,                                -- the change, as in action_done
  check (signed_by is distinct from asked_by),
  check (state <> 'signed' or signed_by is not null and key is not null), check ((state = 'asked') <= (expires is not null)), check ((state = 'more') <= (time_left is not null)));
create unique index second_signature_waiting on second_signature (case_id, action, target) where state in ('asked', 'more');
create index second_signature_by_case on second_signature (case_id, id);
create index second_signature_decided on second_signature (signed_by, decided_at) where signed_by is not null;

-- What a person prepared may also wait for this. proved: the customer proved who they are, and there was nothing else to show them.
-- confirmed: they confirmed it and it lacks the second signature. to_second: it is asked for. unsigned: it did not get it
alter table case_action drop constraint case_action_state_check,
  add constraint case_action_state_check check (state in ('waiting', 'running', 'done', 'failed', 'unknown', 'declined', 'refused', 'withdrawn', 'to_sign', 'proved', 'confirmed', 'to_second', 'unsigned'));
