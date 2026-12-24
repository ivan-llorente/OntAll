"use client";
// One conversation, /conversations/<number>: what was said, and what happened inside. What is personal has already been hidden by the server.
import { type ReactNode, useEffect, useRef, useState } from "react";
import { Screen, useRest } from "@/frame/screen";
import type { Desk } from "@/lib/desk";
import { and, capital, many, sort, when } from "@/lib/words";
import { useExporter } from "@/parts/exporter";
import { Fold, useAct, useAfter } from "@/parts/parts";
import { To } from "@/parts/to";
import { Ended, LOST, type Result, type Row } from "../result";

type Piece = { id: string; name: string; kind?: string; version?: number };
type Message = { who: string; origin?: keyof typeof FROM; text: string };
type Check = { text: string; holds: boolean | null; excepted?: boolean; waits?: boolean; unknown?: boolean; values: string[] };
type Inside = { kind: keyof typeof BY; title: string; text: string; main: Piece[]; rest: Piece[]; recorded: boolean; checks?: Check[]; values?: any; rule?: string; arrived?: boolean };     // each kind has some of these
type Hidden = { field: string; mark: string; kind: string; open: boolean; until: string };
type Trace = {
  number: number; title: string; cases: string[]; country?: string; language?: string; started: string; result: Result; says: string; lost: boolean; test: boolean; invented: boolean; ended: boolean; clear: boolean; forgotten?: string; who: string; customer?: string;
  minutes: number; days: number; deleted_on: string; turns: { n: number; at: string; said: Message[]; steps: Inside[] }[]; pieces: Required<Piece>[]; hidden: Hidden[]; similar?: Row[]; can: { reveal: boolean; hide: boolean; finding: boolean; export: boolean };
  remarks: { text: string; finding: boolean; department?: string; by: string; at: string; answer?: string; answered_by?: string }[] };

const FROM = { model: "Written by the model", approved_text: "Approved text, put there by code", interface: "Text of the page", person: "Written by a person of the team", button: "With a button" };
const BY = { read: "model", noted: "model", proposed: "model", gate: "code", result: "code", handover: "code", note: "code" };
const WHO: Record<string, string> = { visitor: "Somebody who had not signed in", representative: "Somebody who wrote for another person", agent: "A human agent, with their assistant" };
const day = (at: string) => new Date(at).toLocaleDateString("en-GB", { day: "numeric", month: "long", year: "numeric" });

export default function One() {
  const n = Number(useRest()[0]), number = Number.isInteger(n) && n > 0 ? n : 0;
  return <Screen name="conversations" exact={false} load={desk => desk.call<Trace>("trace_get", { number })}>{(desk, first) => <Rebuilt desk={desk} number={number} first={first} />}</Screen>;
}

function Rebuilt({ desk, number, first }: { desk: Desk; number: number; first: Trace }) {
  const [data, setData] = useState(first), [turn, setTurn] = useState(0), h1 = useRef<HTMLHeadingElement>(null), after = useAfter(), open = data.hidden.filter(h => h.open), until = Math.min(...open.map(h => +new Date(h.until)));
  const { file, wrong } = useExporter(desk, { what: "conversation", number }, "Export the conversation");
  useEffect(() => {      // when its time ends, the page asks again, and the server does not send it
    if (!Number.isFinite(until)) return;
    const t = setTimeout(async () => { try { const got = await desk.call<Trace>("trace_get", { number }); if (desk.alive()) { setData(got); desk.say("The datum is hidden again."); } } catch { location.reload(); } }, Math.max(1000, Math.min(until - Date.now() + 500, 2 ** 31 - 1)));
    return () => clearTimeout(t);
  }, [until, data, desk, number]);
  const changed = (got: Trace, said: string) => { if (!desk.alive()) return; setData(got); setTurn(turn + 1); after(() => h1.current?.focus()); desk.say(said); };
  return <>
    <div className="stack">
      <nav className="crumbs" aria-label="Where you are"><To href="/conversations">Conversations</To></nav>
      <div className="head"><div>
        <h1 ref={h1} tabIndex={-1}>{data.title}</h1>
        <p className="note">{[data.cases.length ? `Case ${data.cases.join(", ")}` : `Conversation ${data.number}`, data.country, data.language, when(data.started)].join(". ")}</p>
        <div className="row"><Ended r={data} />{data.lost && <span className="tag bad">{LOST}</span>}{data.test && <span className="tag">Test</span>}{data.invented && <span className="tag other">Invented</span>}{!data.ended && <span className="tag wait">Still open</span>}</div>
      </div></div>
      <Actions key={turn} desk={desk} number={number} data={data} changed={changed} />
      {data.clear && <div className="notice"><p>You have a case of this conversation, so nothing is hidden. Use it only for that case.</p></div>}
      {!!open.length && <div className="notice"><p>You can see {and(open.map(h => h.kind.toLowerCase()))} until {new Date(until).toLocaleTimeString("en-GB", { hour: "2-digit", minute: "2-digit", timeZoneName: "short" })}. It stays in your name.</p></div>}
      {data.forgotten && <div className="notice"><p>Its values and figures were deleted on {day(data.forgotten)}, because the time that they are kept has passed. What was decided stays.</p></div>}
    </div>
    <div className="columns trace-page">
      <div className="stack wide"><section className="panel">
        <h2>{WHO[data.who] || (data.customer ? `Customer, ${data.customer}` : "Customer")}</h2>
        {!data.clear && <p className="note">Personal data are hidden. Seeing one needs a reason and a case, lasts {data.minutes} minutes and stays in your name.</p>}
        {data.turns.map(t => <section key={t.n} className="exchange">
          <div className="stack spoken"><h3>{data.turns.length > 1 && `Turn ${t.n}. `}What was said</h3><p className="note small">{when(t.at)}</p>{t.said.length ? t.said.map((m, n) => <Said key={n} m={m} />) : <p className="note">Not recorded</p>}</div>
          <div className="stack"><h3>What happened inside</h3>{t.steps.length ? <ul className="trace">{t.steps.map((s, n) => <Happened key={n} s={s} n={n} />)}</ul> : <p className="note">Nothing apart from what was said.</p>}</div>
        </section>)}
      </section></div>
      <div className="stack wide">
        {data.similar && <section className="panel"><h2>Similar cases</h2><p className="note">The same action in the same country.</p>{data.similar.length ? <ul className="rows">{data.similar.map(r => <li key={r.number} className="row found"><To href={`/conversations/${r.number}`}>{r.cases.length ? `Case ${r.cases[0]}` : `Conversation ${r.number}`}</To><Ended r={r} /><span className="note">{when(r.at)}</span></li>)}</ul> : <p>There are none.</p>}</section>}
        <section className="panel"><h2>Notes</h2>{data.remarks.length ? <ul className="rows">{data.remarks.map((r, n) => <li key={n} className="stack tight"><p>{r.text}</p><p className="note">{r.finding ? `Finding for ${r.department}, by` : "By"} {r.by}, {when(r.at)}</p>
          {r.answer ? <><p className="quote">{r.answer}</p><p className="note">Answered by {r.answered_by}</p></> : r.finding && <p className="note">Not answered yet</p>}</li>)}</ul> : <p className="note">Nobody has written one.</p>}</section>
        <section className="panel"><h2>How long it is kept</h2><p className="note">{data.forgotten ? "Only what was said without figures, and what was decided, is left." : `The values and the figures of the messages are deleted ${data.days} days after the last message: on ${day(data.deleted_on)}. The result stays.`}</p>{data.can.export && <>{file}{wrong}</>}</section>
      </div>
    </div>
  </>;
}

const Said = ({ m }: { m: Message }) => <div className={`msg${m.who === "customer" ? " me" : m.origin === "model" ? "" : " fixed"}`}>
  <span className="only-read">{m.who === "customer" ? "The customer: " : "The chat: "}</span>{m.text}{(m.origin || m.who === "chat") && <small>{m.origin ? FROM[m.origin] : "Who wrote it: not recorded"}</small>}
</div>;

const Happened = ({ s, n }: { s: Inside; n: number }) => { const by = s.title.startsWith("Read the") ? "data" : BY[s.kind]; return <li><span className={`by by-${by}`}>{capital(by)}</span><div><b>{n + 1}. {s.title}</b><Within s={s} /></div></li>; };

const answer = (c: Check) => c.excepted ? ["No, but it was authorised", "wait"] : c.waits ? ["Waiting for a datum", ""] : c.unknown ? ["Could not be checked", "bad"] : c.holds === null ? ["Not reached", ""] : c.holds ? ["Yes", "good"] : ["No", "bad"];
function Within({ s }: { s: Inside }) {
  if (s.kind === "read") {
    const list = (all: Piece[]) => <ul>{all.map((p, n) => <li key={n}>{p.version ? `«${p.name}», version ${p.version}` : `«${p.name}»`}{!p.version && s.recorded && <span className="note">, never published</span>}{p.kind && <span className="note">, {sort(p.kind).toLowerCase()}</span>}</li>)}</ul>;
    return <>{!!s.main.length && list(s.main)}{!s.recorded && <p className="note">Version: Not recorded</p>}{!!s.rest.length && <Fold title={`${many(s.rest.length, "more piece")} that came with the topic`}>{list(s.rest)}</Fold>}</>;
  }
  if (s.kind === "gate") return !s.checks ? <p className="note">Not recorded: this conversation is from before each check was kept. Below is the rule that decided.</p> : <>
    <ol className="checks">{s.checks.map((c, n) => { const [text, tag] = answer(c); return <li key={n} className={c.holds === null ? "later" : ""}><div><span>{c.text}</span>{c.values.map(v => <span key={v} className="note">{v}</span>)}</div><span className={`tag ${tag}`}>{text}</span></li>; })}</ol>
    {s.values === "off" ? <p className="note">The values were not kept: the settings said so.</p> : s.values === "deleted" && <p className="note">The values were deleted, because the time that they are kept has passed.</p>}
  </>;
  if (s.kind === "result") return <><p>{s.text}</p>{s.rule && <p className="note">Rule: {s.rule}</p>}</>;
  if (s.kind === "handover") return <p className={s.arrived === false ? "wrong" : ""}>{s.text}</p>;
  return <><p>{s.text}</p>{(s.values || []).map((v: string) => <p key={v}>{v}</p>)}{s.kind === "proposed" && !s.values.length && <p className="note">No values are kept.</p>}</>;
}

// ---- What can be done from here. One form at a time
type Field = { name: string; label: string; rows?: number; choices?: [string, string][]; begin?: string };
type Form = { name: string; says: string; fields: Field[]; go: string; work: (given: Record<string, string>) => Promise<unknown> };

function Actions({ desk, number, data, changed }: { desk: Desk; number: number; data: Trace; changed: (got: Trace, said: string) => void }) {
  const [open, setOpen] = useState<Form | null>(null), ways = useRef<HTMLDivElement>(null), after = useAfter(), closed = data.hidden.filter(h => !h.open), forms: Form[] = [];
  if (data.pieces.length) forms.push({ name: "Create a proposal from here", says: "It opens a draft with the piece, and the draft remembers this conversation. Customers get nothing new until it is signed.", go: "Open the draft",
    fields: [{ name: "card", label: "Piece to change", choices: data.pieces.map((p, i) => [String(i), `${p.name}, ${sort(p.kind).toLowerCase()}`]) }],
    work: async ({ card }) => { const p = data.pieces[Number(card)], d = await desk.call("trace_draft", { number, kind: p.kind, card: p.id }); await desk.visit(`/drafts/${d.id}`, { kind: d.kind, card: d.card }); } });
  if (data.can.reveal && closed.length) forms.push({ name: "See a hidden datum", says: `You will see this one only, for ${data.minutes} minutes. It stays in your name, and independent control reads it.`, go: `See it for ${data.minutes} minutes`,
    fields: [{ name: "field", label: "Which one", choices: closed.map(h => [h.field, `${h.mark}: ${h.kind.toLowerCase()}`]) }, { name: "reason", label: "Why you need it", rows: 2 }, { name: "case", label: "Number of the case or complaint", begin: data.cases[0] }],
    work: async given => changed(await desk.call("trace_reveal", { number, ...given }), "The datum is in view.") });
  if (data.can.hide) forms.push({ name: "This should be hidden", says: "A name or a number that is still in view. It is hidden in this conversation from now on.", go: "Hide it", fields: [{ name: "text", label: "What it is, as it is written" }],
    work: async given => changed(await desk.call("trace_hide", { number, ...given }), "It is hidden now.") });
  forms.push({ name: "Write a note", says: "It goes beside the conversation, with your name. The conversation does not change.", go: "Save the note", fields: [{ name: "text", label: "Note", rows: 3 }], work: async given => changed(await desk.call("trace_remark", { number, ...given }), "The note is saved.") });
  if (data.can.finding) forms.push({ name: "Note a finding", says: "It goes to whoever is in charge of the department, to look at. It changes nothing.", go: "Send the finding", fields: [{ name: "text", label: "What you have found", rows: 3 }],
    work: async given => changed(await desk.call("trace_remark", { number, ...given, finding: true }), "The finding is sent.") });
  return <>
    <div className="row" ref={ways}>{forms.map(f => <button key={f.name} type="button" onClick={() => setOpen(f)}>{f.name}</button>)}</div>
    <div>{open && <Fill key={open.name} {...open} close={() => { const n = forms.findIndex(f => f.name === open.name); after(() => ways.current?.querySelectorAll("button")[n]?.focus()); setOpen(null); }} />}</div>
  </>;
}

function Fill({ name, says, fields, go, work, close }: Form & { close: () => void }) {
  const [given, setGiven] = useState<Record<string, string>>(() => Object.fromEntries(fields.map(f => [f.name, f.begin ?? f.choices?.[0][0] ?? ""]))), { busy, run, wrong, failed } = useAct(), box = useRef<HTMLDivElement>(null);
  useEffect(() => { if (failed?.field) box.current?.querySelector<HTMLElement>(`[name="${failed.field}"]`)?.focus(); }, [failed]);
  const input = (f: Field, n: number): ReactNode => {
    const props = { name: f.name, autoFocus: !n, value: given[f.name], onChange: (e: { target: { value: string } }) => setGiven({ ...given, [f.name]: e.target.value }) };
    return f.choices ? <select {...props}>{f.choices.map(([v, text]) => <option key={v} value={v}>{text}</option>)}</select> : f.rows ? <textarea {...props} rows={f.rows} maxLength={2000} /> : <input {...props} maxLength={2000} />;
  };
  return <div className="stack boxed" ref={box}>
    <h2>{name}</h2><p className="note">{says}</p>
    {fields.map((f, n) => <label key={f.name} className="field">{f.label}{input(f, n)}</label>)}
    <div className="row"><button type="button" className="main" disabled={busy} onClick={() => run(() => work(given))}>{go}</button><button type="button" className="plain" onClick={close}>Cancel</button></div>
    {wrong}
  </div>;
}
