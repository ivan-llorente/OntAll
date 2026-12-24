"use client";
// The supervisor's shift: the cases by the time they have left, what waits for a decision and which languages nobody speaks.
// The server works out the order each time, and it is asked again every few seconds.
import { type ReactNode, useEffect, useRef, useState } from "react";
import { Screen } from "@/frame/screen";
import type { Desk, Refused } from "@/lib/desk";
import { many } from "@/lib/words";
import { Facts, Table, useEvery, Wrong } from "@/parts/parts";
import { To } from "@/parts/to";

type Case = { id: string; customer: string; complaint?: string; number: string; team: string; country: string; needs: string; by_model: boolean; kind: string; test: boolean; lacks: boolean; language: string; turn: string; blocked: boolean; assigned: boolean; due?: { late: boolean; says: string }; hurry: boolean; no_term: string };
type Decision = { id: number; case: string; says: string; by: string; at: string; number: string; reason: string; blocked?: string; values?: string; checked: string[]; effect?: string; limit?: string; why_not?: string; yours: boolean; can: boolean; button: string; amount?: { money: boolean } };
type Gap = { language: string; cases: number; complaints: number; team: string; country: string };
type Quick = { yours: boolean; who: string; says: string; review: { number: string; talk: string }[] };
type Shift = { heading: string; now: string; supervises: boolean; cases: Case[]; decisions: Decision[]; gaps: Gap[]; gap: string; quick: Quick[] };
type People = { had: string | null; had_name: string; customer: string; language: string; says: string; apart?: string; people: { id: string; name: string; has: boolean; cases: number; speaks: boolean | null; you: boolean }[] };
type Done = (says: string) => Promise<void>;

export default () => <Screen name="shift" load={desk => desk.call<Shift>("shift_get")}>{(desk, first) => <Now desk={desk} first={first} />}</Screen>;

function Now({ desk, first }: { desk: Desk; first: Shift }) {
  const [got, setGot] = useState(first), [lost, setLost] = useState(""), [wrong, setWrong] = useState(""), [told, setTold] = useState(""), [giving, setGiving] = useState<{ of: Case; to: People } | null>(null);
  const h1 = useRef<HTMLHeadingElement>(null), decide = useRef<HTMLElement>(null), asked = new Map(got.decisions.map(d => [d.case, d.id]));
  async function look() {
    try {
      const now = await desk.call<Shift>("shift_get");
      if (!desk.alive()) return;
      if (now.heading !== got.heading) { document.title = `${now.heading}, ${desk.companyName}`; desk.say(now.heading); }
      setGot(now); setLost("");
    } catch (e) { if (desk.alive()) setLost(`This is not up to date. ${(e as Error).message}`); }
  }
  useEvery(15_000, look);
  const done: Done = async says => { await look(); if (desk.alive()) { desk.say(says); setTold(says); } };
  async function give(c: Case) {
    setWrong("");
    try { const to = await desk.call<People>("shift_people", { case: c.id }); if (desk.alive()) setGiving({ of: c, to }); } catch (e) { setWrong((e as Error).message); look(); }
  }
  const see = (id: number) => { const card = decide.current?.querySelector(`[data-id="${id}"]`) ?? decide.current; card?.scrollIntoView({ block: "start" }); card?.querySelector("h3")?.focus({ preventScroll: true }); };
  const cells = (c: Case): ReactNode[] => [
    <><To href={c.complaint ? `/complaints/${encodeURIComponent(c.complaint)}` : `/cases/${encodeURIComponent(c.id)}`}>{c.customer}</To><span className="note">{c.number}, {c.team}, {c.country}</span></>,
    <div key="needs"><span>{c.needs}</span>{c.by_model && <span className="note small">Summed up by the AI</span>}
      {(c.kind === "urgent" || c.kind === "complaint" || c.test) && <span className="row">{c.kind === "urgent" ? <span className="tag bad">Urgent</span> : c.kind === "complaint" && <span className="tag other">Complaint</span>}{c.test && <span className="tag">Test</span>}</span>}</div>,
    c.lacks ? <span className="strong">{c.language}</span> : c.language,
    <div key="turn">{asked.has(c.id) ? <button type="button" className="ask" onClick={() => see(asked.get(c.id)!)}>{c.turn}</button> : <span className={c.blocked ? "tag bad" : ""}>{c.turn}</span>}
      <button type="button" data-give={c.id} onClick={() => give(c)}>{c.assigned ? "Reassign" : "Assign"}</button></div>,
    c.due ? <span className={c.due.late ? "tag bad" : c.hurry ? "tag wait" : ""}>{c.due.says}</span> : <span className="note">{c.no_term}</span>];

  return <>
    <div className="stack">
      <div className="head"><div><h1 ref={h1} tabIndex={-1}>{got.heading}</h1><p className="note">{got.now}</p></div></div>
      <p className="note told" role="status">{told}</p>
      <Wrong>{lost}</Wrong><Wrong>{wrong}</Wrong>
    </div>
    {got.supervises && (got.cases.length ? <Table cls="attended shift" heads={["Customer", "What they need", "Language", "Whose turn it is", "Due"]} rows={got.cases.map(c => ({ key: c.id, cells: cells(c) }))} />
      : <div className="empty"><p>A case appears here when the chat passes a customer to a person of your teams.</p></div>)}
    {!!got.decisions.length && <section className="panel" id="decisions" ref={decide} tabIndex={-1}>
      <h2>It needs your decision</h2>
      {got.decisions.map(d => <Decide key={d.id} d={d} desk={desk} look={look} done={async says => { await done(says); h1.current?.focus(); }} />)}
    </section>}
    <div className="pair">
      {got.supervises && <div className="stack"><section className="panel"><h2>Gaps today</h2>{got.gaps.length ? <>
        <ul className="rows">{got.gaps.map(g => <li key={`${g.language} ${g.team} ${g.country}`}><b>{g.language}</b><p className="note">{lacks(g)}</p></li>)}</ul><p className="note">{got.gap}</p>
      </> : <p className="note">Somebody speaks the language of every open case.</p>}</section></div>}
      {(!!got.quick.length || !got.supervises) && <div className="stack"><section className="panel"><h2>Signatures that are too quick</h2>{got.quick.length ? <ul className="rows">{got.quick.map(q => <li key={q.who} className="stack tight">
        <b>{q.yours ? "Yours" : q.who}</b><p>{q.says}</p>{!!q.review.length && <ul className="links">{q.review.map(r => <li key={r.talk}><To href={`/conversations/${r.talk}`}>{r.number}</To></li>)}</ul>}
      </li>)}</ul> : <p className="note">Nobody has authorised almost everything in a few seconds this week.</p>}</section></div>}
    </div>
    {giving && <Give key={giving.of.id} {...giving} desk={desk} look={look} done={done} close={() => { const id = giving.of.id; setGiving(null); setTimeout(() => (document.querySelector<HTMLElement>(`[data-give="${CSS.escape(id)}"]`) ?? h1.current)?.focus({ preventScroll: true })); }} />}
  </>;
}

const lacks = (g: Gap) => `${many(g.cases, "case")}${g.complaints ? `, ${g.complaints === g.cases ? (g.cases === 1 ? "a complaint" : "all complaints") : `${g.complaints} of them ${g.complaints === 1 ? "a complaint" : "complaints"}`}` : ""}. ${g.team}, ${g.country}`;

/** Giving a case to somebody */
function Give({ of, to, desk, look, done, close }: { of: Case; to: People; desk: Desk; look: () => Promise<void>; done: Done; close: () => void }) {
  const dialog = useRef<HTMLDialogElement>(null), cancel = useRef<HTMLButtonElement>(null), [busy, setBusy] = useState(false), [wrong, setWrong] = useState("");
  useEffect(() => { if (!dialog.current!.open) dialog.current!.showModal(); }, []);
  useEffect(() => { if (wrong && !busy) cancel.current?.focus(); }, [wrong, busy]);
  const says = (p: People["people"][number]) => [p.has ? "Has it now" : null, p.cases ? many(p.cases, "case") : p.has ? "no cases" : "No cases", p.speaks === null ? "languages not noted" : p.speaks ? `speaks ${to.language}` : `does not speak ${to.language}`].filter(Boolean).join(", ");
  async function give(id: string) {
    setBusy(true); setWrong("");
    try { const got = await desk.call<{ says: string }>("shift_assign", { case: of.id, to: id, had: to.had }); dialog.current?.close(); await done(got.says); } catch (e) { setWrong((e as Error).message); setBusy(false); look(); }
  }
  return <dialog ref={dialog} className="giving" aria-labelledby="giving-title" onClose={close}>
    <h2 id="giving-title">{to.had ? "Reassign" : "Assign"} the case of {to.customer}</h2>
    <p className="note">{to.says}</p>
    {to.apart && <p className="note">{to.apart}</p>}
    {!to.people.some(p => !p.has) && <p>There is nobody else who can have it.</p>}
    <ul className="rows">{to.people.map(p => <li key={p.id} className="row"><div className="grow"><b>{p.name}</b><p className="note">{says(p)}</p></div>{!p.has && <button type="button" disabled={busy} onClick={() => give(p.id)}>{p.you ? "Take it myself" : `Give it to ${p.name}`}</button>}</li>)}</ul>
    <p className="note">{to.had ? `${to.had_name} is told. What was being written to the customer goes with the case.` : "They are told when they open their cases."}</p>
    <Wrong>{wrong}</Wrong>
    <div className="row"><button type="button" className="plain" ref={cancel} disabled={busy} onClick={() => dialog.current!.close()}>Cancel</button></div>
  </dialog>;
}

/** What only a supervisor can decide */
function Decide({ d, desk, look, done }: { d: Decision; desk: Desk; look: () => Promise<void>; done: Done }) {
  const [note, setNote] = useState(""), [amount, setAmount] = useState(""), [other, setOther] = useState(false), [busy, setBusy] = useState(false), [wrong, setWrong] = useState(""), another = useRef<HTMLButtonElement>(null), back = useRef(false), whom = d.by.split(" ")[0];
  useEffect(() => { if (!other && back.current) another.current?.focus(); back.current = other; }, [other]);
  async function send(given: { how: string; amount?: number | null }) {
    setBusy(true); setWrong("");
    try { const got = await desk.call<{ says: string }>("exception_decide", { id: d.id, note, ...given }); await done(got.says); } catch (e) { setWrong((e as Error).message); setBusy(false); if ((e as Refused).status === 409) look(); }
  }
  const press = (text: string, given: () => Parameters<typeof send>[0], cls?: string) => <button type="button" className={cls} disabled={busy} onClick={() => send(given())}>{text}</button>;
  const rows: [string, ReactNode][] = [["Reason", d.reason]];
  if (d.blocked) rows.push(["What says no", d.blocked]);
  if (d.values) rows.push(["What it carries", d.values]);
  if (d.checked.length) rows.push(["Checked by code", <ul key="checked">{d.checked.map(x => <li key={x}>{x}</li>)}</ul>]);
  if (d.effect) rows.push(["What changes", d.effect]);
  if (d.limit) rows.push(["The most you can authorise", d.limit]);
  return <article className="boxed stack" data-id={d.id}>
    <h3 tabIndex={-1}>{d.says}</h3><p className="note">Asked at {d.at}, case {d.number}</p><Facts rows={rows} />
    {d.why_not && <p className="notice">{d.why_not}</p>}
    {d.yours ? <p className="note">You asked for it, so somebody else has to decide.</p> : <>
      <label className="field">Note for {whom}, if you want<input maxLength={500} value={note} onChange={e => setNote(e.target.value)} /></label>
      <div className="row">
        {d.can && press(d.button, () => ({ how: "authorise" }), "main")}{press("Refuse", () => ({ how: "refuse" }))}
        {d.amount && !other && <button type="button" ref={another} disabled={busy} onClick={() => setOther(true)}>Ask for another amount</button>}
      </div>
      {other && <div className="stack">
        <label className="field narrow">Which amount{d.amount?.money && ", in euros"}<input autoFocus type="number" min={0} step="any" name="amount" value={amount} onChange={e => setAmount(e.target.value)} /></label>
        <p className="note">{whom} has to ask for it again with that amount.</p>
        <div className="row">{press("Ask for it", () => ({ how: "another", amount: amount === "" ? null : Number(amount) }), "main")}<button type="button" className="plain" disabled={busy} onClick={() => { setAmount(""); setOther(false); }}>Cancel</button></div>
      </div>}
      {d.can && <p className="note">It counts for an hour, once, and only for exactly this.</p>}
    </>}
    <Wrong>{wrong}</Wrong><To href={`/cases/${encodeURIComponent(d.case)}`}>Open the case</To>
  </article>;
}
