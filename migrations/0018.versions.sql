-- depends: 0017.inbox

-- What has been in use and since when, and the versions of each piece. A release is a copy of everything, and most of them do not change a given piece.
create table publication (                 -- each time that a release begins to be the one that customers get
  id bigint generated always as identity primary key, company text not null, at timestamptz not null default now(),
  release bigint not null,                 -- its number. Not a reference: the history stays when an earlier release is deleted
  how text not null check (how in ('files', 'draft', 'terminal', 'restored')),      -- load.py loaded the files, somebody signed a draft, or load.py --use: one that had never been in use, or one that had
  draft bigint references draft on delete set null,       -- the draft that was signed
  note text not null default '');          -- the note of the release
create index publication_by_company on publication (company, id);

create table piece_version (
  company text not null, kind text not null, card text not null,
  version int not null,                    -- 1, 2, 3... in the order in which customers got them
  publication bigint not null references publication on delete cascade,      -- the one that began it
  release bigint not null, draft bigint references draft on delete set null, at timestamptz not null,      -- as in that publication
  department text not null,                -- if it was removed, the one that it had
  body jsonb,                              -- the whole card, in the format of the files. Empty if it was removed
  primary key (company, kind, card, version));
create index piece_version_by_publication on piece_version (publication);

create function save_versions(which bigint) returns void language sql as $$      -- a new version of each piece that is not as it was in the last one. The date of its review does not count
  insert into piece_version (company, kind, card, version, publication, release, draft, at, department, body)
  select p.company, coalesce(n.kind, l.kind), coalesce(n.id, l.card), coalesce(l.version, 0) + 1, p.id, p.release, p.draft, p.at, coalesce(n.department, l.department), n.body
  from publication p,
    lateral (select kind, id, department, body from source_card where release = p.release) n
    full join (select distinct on (v.kind, v.card) v.kind, v.card, v.version, v.department, v.body from piece_version v
               where v.company = (select company from publication where id = which) order by v.kind, v.card, v.version desc) l on l.kind = n.kind and l.card = n.id
  where p.id = which and (n.body - 'reviewed') is distinct from (l.body - 'reviewed')
$$;

alter table draft add column from_version int;     -- it began as this version of its piece, to go back to it

-- What is known of the releases that there already are: only the last time that each one was published. A release published as it was made has the same date in both
do $$
declare r record; made bigint;
begin
  for r in
    select x.* from (
      select id, company, active, activated as at, note, case when activated <> loaded then case when exists (select 1 from release o where o.company = e.company and o.id > e.id and o.activated < e.activated) then 'restored' else 'terminal' end
                                                              when origin = 'draft' then 'draft' else 'files' end as how, draft
      from release e where activated is not null
      union all      -- signed, and restored later: the day it was signed is in its request
      select e.id, e.company, false, q.ended_at, e.note, 'draft', e.draft from release e join draft d on d.release = e.id join signature_request q on q.draft = d.id and q.ended = 'published' where e.activated <> e.loaded) x
    order by x.company, x.active, x.at, x.id
  loop
    insert into publication (company, at, release, how, draft, note) values (r.company, r.at, r.id, r.how, case when r.how = 'draft' then r.draft end, r.note) returning id into made;
    perform save_versions(made);
  end loop;
end $$;
