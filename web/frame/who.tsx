"use client";
// Who you are, in the header: a button that opens two steps, first the department and then the person. The sign-in is simulated.
// Which groups there are and who is in each one is said by the server (`groups` in desk/people.py).
import { type Ref, useEffect, useImperativeHandle, useRef, useState } from "react";
import { type Person, type Place, store, stored } from "@/lib/desk";

const FEW = 8;        // up to so many people are shown all at once, without the first step
const RECENT = 3;     // how many of the last ones are offered above
const EVERYONE = "*all";
type Row = { id: string; does?: string };      // `does`: what they are in that group. Without it, all that they are

/** `chosen(id)`: somebody was picked, or nobody. `ref.open()` opens it from another part of the page */
export function Who({ people, groups, person, company, chosen, ref }: { people: Person[]; groups: Place[]; person: string | null; company: string; chosen: (id: string | null) => void; ref?: Ref<{ open: () => void }> }) {
  const [open, setOpen] = useState(false), [looking, setLooking] = useState(""), [last, setLast] = useState<string[]>([]);
  const box = useRef<HTMLDivElement>(null), button = useRef<HTMLButtonElement>(null), panel = useRef<HTMLDivElement>(null);
  const now = people.find(p => p.id === person), said = now ? `${now.name}, ${now.role[0].toLowerCase()}${now.role.slice(1)}` : "Nobody yet";
  const recent = () => (stored(`recent-${company}`) || "").split(",").filter(id => people.some(p => p.id === id));
  const has = (group: string | null, id: string) => !!groups.find(g => g.id === group)?.people.some(p => p.id === id);

  function show() {
    const before = stored(`group-${company}`);     // where they were picked from, if they are still there
    setLooking(people.length <= FEW ? EVERYONE : !person ? "" : before && (before === EVERYONE || has(before, person)) ? before : groups.find(g => has(g.id, person))?.id || EVERYONE);
    setLast(recent().filter(id => id !== person).slice(0, RECENT)); setOpen(true);
  }
  const close = () => { setOpen(false); button.current?.focus(); };
  function pick(id: string | null) {
    if (id) {
      store(`recent-${company}`, [id, ...recent().filter(x => x !== id)].slice(0, RECENT + 1).join(","));
      if (looking === EVERYONE || has(looking, id)) store(`group-${company}`, looking);
    }
    close(); if (id !== person) chosen(id);
  }
  useImperativeHandle(ref, () => ({ open: show }));
  useEffect(() => {
    if (!open) return;
    panel.current!.scrollTop = 0; (panel.current!.querySelector("select") ?? panel.current!.querySelector("button"))?.focus();
    const outside = (e: PointerEvent) => { if (!box.current?.contains(e.target as Node)) setOpen(false); };
    document.addEventListener("pointerdown", outside);
    return () => document.removeEventListener("pointerdown", outside);
  }, [open]);

  const list = (title: string, rows: Row[]) => <section><h2>{title}</h2><ul>{rows.map(({ id, does }) => {
    const p = people.find(x => x.id === id)!;
    return <li key={id}><button type="button" aria-current={id === person || undefined} onClick={() => pick(id)}><b>{p.name}</b> <small>{does || p.does}</small></button></li>;
  })}</ul></section>;
  const some = (label: string, across: boolean) => { const all = groups.filter(g => g.across === across); return !!all.length && <optgroup label={label}>{all.map(g => <option key={g.id} value={g.id}>{`${g.name} (${g.people.length})`}</option>)}</optgroup>; };
  const group = groups.find(g => g.id === looking), others = !group || group.across ? [] : (groups.find(g => g.id === "*every")?.people ?? []).filter(p => !has(looking, p.id));     // below those of a department, those who work in all of them

  return <div className="pick" id="f-l-person" ref={box} onBlur={e => { if (e.relatedTarget && !e.currentTarget.contains(e.relatedTarget)) setOpen(false); }}
    onKeyDown={e => { if (e.key === "Escape" && open) { e.stopPropagation(); close(); } }}>
    <button ref={button} id="f-person" type="button" title={said} aria-expanded={open} aria-controls="f-picker" onClick={() => open ? setOpen(false) : show()}><small>Staff (simulated sign-in)</small><span>{said}</span></button>
    <div ref={panel} id="f-picker" role="group" aria-label="Who are you?" hidden={!open}>{open && <>
      {people.length > FEW && !!last.length && list("Recent", last.map(id => ({ id })))}
      {people.length > FEW && <label className="field">Department<select value={looking} onChange={e => setLooking(e.target.value)}>
        {!looking && <option value="">Choose a department</option>}
        {some("Departments", false)}{some("Across departments", true)}<option value={EVERYONE}>{`Everyone, by name (${people.length})`}</option>
      </select></label>}
      <div className="stack">
        {looking === EVERYONE ? list("Person", people) : group && list("Person", group.people)}
        {!!others.length && list("Also works in every department", others)}
      </div>
      {person && <button type="button" onClick={() => pick(null)}>Sign out</button>}
    </>}</div>
  </div>;
}
