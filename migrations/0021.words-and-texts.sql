-- depends: 0020.requests-and-complaints

-- The words of customers and the fixed texts, which are in languages.yaml and not in cards. A draft changes them with an edit of kind 'document' and card 'languages',
-- whose body has only the texts that change: {"words.account.ca": [...], "approved_texts.handover.gl": "..."}. In piece_version each text is a card by itself, of kind 'document'.
create table text_review (                 -- what is known of a text with that original. Of the same four, the last row counts. Without any, an AI wrote it and nobody has reviewed it
  id bigint generated always as identity primary key, company text not null,
  text text not null,                      -- its address without the language: approved_texts.handover
  language text not null,
  said text not null, original text not null,      -- fingerprints of the text and of its original. If one of them changes, what was said does not count
  state text not null check (state in ('reviewed', 'signed', 'changed')),      -- by a reviewer of that language, by somebody who is not one, or the original changed and it did not
  person text,                             -- empty if code saw it: 'changed'
  draft bigint references draft on delete set null,        -- the one that was signed, if it was that way
  publication bigint references publication on delete cascade, at timestamptz not null default now(),
  check ((state = 'changed') = (person is null)));
create index text_review_by_text on text_review (company, text, language);

create table text_question (               -- a reviewer does not understand the original. The department that looks after it sees it in its inbox
  id bigint generated always as identity primary key, company text not null, text text not null, language text not null,
  original text not null,                  -- a fingerprint: once the original changes, the question is answered
  note text not null check (note <> ''), by text not null, at timestamptz not null default now(),
  answer text, answered_by text, answered_at timestamptz,      -- why the original stays as it is
  check ((answer is null) = (answered_at is null)));
create index text_question_open on text_question (company) where answer is null;

create or replace function save_versions(which bigint) returns void language sql as $$      -- as it was, but only for the cards. assistant/texts.py saves the versions of the texts
  insert into piece_version (company, kind, card, version, publication, release, draft, at, department, body)
  select p.company, coalesce(n.kind, l.kind), coalesce(n.id, l.card), coalesce(l.version, 0) + 1, p.id, p.release, p.draft, p.at, coalesce(n.department, l.department), n.body
  from publication p,
    lateral (select kind, id, department, body from source_card where release = p.release) n
    full join (select distinct on (v.kind, v.card) v.kind, v.card, v.version, v.department, v.body from piece_version v
               where v.company = (select company from publication where id = which) and v.kind <> 'document' order by v.kind, v.card, v.version desc) l on l.kind = n.kind and l.card = n.id
  where p.id = which and (n.body - 'reviewed') is distinct from (l.body - 'reviewed')
$$;
