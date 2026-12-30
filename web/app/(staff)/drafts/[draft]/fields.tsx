"use client";
// The fields of a piece, one for each type of model.yaml: a text, a list, another piece, several, or rows of texts. What is said of each one is below it.
import { type ReactNode, useRef, useState } from "react";
import { Differs, type Lost } from "@/parts/disagree";
import { and, many, words } from "@/lib/words";
import { Fold, useAfter, Versus } from "@/parts/parts";
import type { Body, Field as Model, Piece } from "../shared";
import { OWN, type Writing } from "./writing";

const LONG = ["answer", "say", "internal", "definition", "description", "covers"];
/** Goes to a part of the page: to what can be written in it, unless the part itself takes the keyboard */
export function go(id: string) { const to = document.getElementById(id); (to?.matches("[tabindex]") ? to : to?.querySelector<HTMLElement>("textarea,input,select,button") ?? to)?.focus({ preventScroll: true }); }

/** What is said of a field, or of by_market.IE: what is wrong, what has no source, and what has changed */
export function About({ w, p, f }: { w: Writing; p: Piece; f: string }) {
  const after = useAfter(), here = <T extends { field: string }>(all: T[]) => all.filter(x => x.field === f), change = p.changes.find(c => c.field === f), may = f.startsWith(OWN) ? p.can.markets.includes(f.slice(OWN.length)) : p.can.common;
  return <div className="about">
    {here(w.data.problems).filter(x => x.kind === p.kind && x.card === p.id).map((x, n) => <p key={`problem ${n}`} className="wrong">{x.text}</p>)}
    {here(p.gaps).map((g, n) => <div key={`gap ${n}`} className="notice"><p>{g.text}</p><button type="button" onClick={() => document.getElementById(`${p.kind}-${f.startsWith(OWN) ? `${f}-source` : "source"}`)?.querySelector<HTMLElement>("input,button")?.focus()}>Add the source</button></div>)}
    {here(p.notices).map((x, n) => <p key={`note ${n}`} className="note">{x.text}</p>)}
    {change && <><div className="row"><span className="tag wait">Changed</span>{may && <button type="button" className="plain" aria-label={`Undo ${change.name}`} onClick={async () => { if (await w.act("undo", { kind: p.kind, card: p.id, field: f })) after(() => go(`${p.kind}-${f}`)); }}>Undo</button>}</div><Fold title="Compare"><Versus before={change.before} after={change.after} /></Fold></>}
    {p.kind === "article" && <Notices w={w} f={f} />}
  </div>;
}

const FIRST = 3;
/** What does not agree with what is already said, below the text that says it */
function Notices({ w, f }: { w: Writing; f: string }) {
  const all = w.notices(f), show = (n: number, to?: number) => all.slice(n, to).map(x => <Differs key={`${x.kind} ${x.other} ${x.state}`} x={x} act={(args, done) => w.act("disagree_answer", args, reply => done(reply as { version?: Lost }))}
    went={async to => { const next = to ? { kind: to.kind, card: to.other } : w.data.pieces.filter(y => y.id !== x.card).map(y => ({ kind: y.kind, card: y.id }))[0]; await w.go(next); }} />);
  return <>{f === "answer" && w.looking && <p className="note" role="status">Looking for what is already said about this</p>}{show(0, FIRST)}{all.length > FIRST && <Fold title={`${all.length - FIRST} more`}><div className="stack">{show(FIRST)}</div></Fold>}</>;
}

/** `target`: the piece, or what a country changes in it. `path`: which country, by_market.IE */
type Given = { w: Writing; p: Piece; field: Model; target: Body; may: boolean; path?: string };

export function Field(g: Given) {
  const c = <Control key={g.w.of(g.p).turn} {...g} />;      // if the text comes from somewhere else, what was on its way to be written begins again
  return g.path ? c : <div className="stack tight">{c}<About w={g.w} p={g.p} f={g.field.name} /></div>;
}

function Control({ w, p, field, target, may, path }: Given) {
  const { name: f, wanted } = field, id = `${p.kind}-${path || f}${path ? `-${f}` : ""}`, label = field.label + (field.internal ? " (internal: customers never see it)" : ""), change = (value: unknown) => { target[f] = value; w.touched(p); };
  const wrong = !path && w.data.problems.some(x => x.kind === p.kind && x.card === p.id && x.field === f), choices = (kind: string) => w.data.choices[kind] ?? [];
  if (wanted === "text" || wanted === "list") return <Text id={id} label={label} help={`${wanted === "list" ? "One on each line. " : ""}${helps(w, p, f)}`} long={wanted === "list" || LONG.includes(f)} may={may} wrong={wrong} gap={may && p.kind !== "topic" && ["answer", "say", "description"].includes(f)}
    value={wanted === "list" ? (target[f] ?? []).join("\n") : target[f] ?? ""} set={x => change(wanted === "list" ? x.split("\n") : x)} />;
  if (wanted.startsWith("ref ")) return <div className="stack tight" id={id}><label className="field">{label}<select disabled={!may} value={target[f] ?? ""} onChange={e => change(e.target.value)}>{choices(wanted.slice(4)).map(c => <option key={c.id} value={c.id}>{c.name}</option>)}</select></label></div>;
  return <fieldset id={id} disabled={!may}><legend>{label}</legend>{wanted.startsWith("refs ") ? <Several name={field.label} all={choices(wanted.slice(5))} has={target[f] ?? []} may={may} set={change} /> : <Rows wanted={wanted} value={target[f]} may={may} set={change} concepts={choices("concept")} />}</fieldset>;
}

function helps(w: Writing, p: Piece, f: string) {
  const { piece, sees } = w.data, n = piece?.topic?.articles ?? 0;
  if (p.kind === "topic" && f === "covers") return `It is what the assistant reads to decide which topic to open.${piece?.topic ? ` ${many(n, "article")} share${n === 1 ? "s" : ""} it.` : ""}`;
  if (p.kind === "article" && f === "questions") return `They help to understand the article once it is open. ${sees?.own && sees.listed ? "They do not change which topic is chosen." : "They also help to find the topic."}`;
  return "";
}

function Text({ id, label, help, long, may, wrong, gap, value, set }: { id: string; label: string; help: string; long: boolean; may: boolean; wrong: boolean; gap: boolean; value: string; set: (text: string) => void }) {
  const input = useRef<HTMLTextAreaElement & HTMLInputElement>(null), after = useAfter(), [rows] = useState(() => Math.min(12, Math.max(2, Math.ceil(value.length / 75), value.split("\n").length)));
  const given = { ref: input, value, readOnly: !may, maxLength: 10000, "aria-invalid": wrong || undefined, onChange: (e: { target: { value: string } }) => set(e.target.value) };
  /** The fact that is missing goes in the text, where the cursor was */
  function put(what: string) {
    const from = input.current!.selectionStart ?? value.length, to = input.current!.selectionEnd ?? from, text = `${from && !/\s$/.test(value.slice(0, from)) ? " " : ""}[Missing: ${what.replaceAll("]", ")").trim()}]`;
    set(value.slice(0, from) + text + value.slice(to)); after(() => { input.current?.focus(); input.current?.setSelectionRange(from + text.length, from + text.length); });
  }
  return <div className="stack tight" id={id}><label className="field">{label}{long ? <textarea rows={rows} {...given} /> : <input {...given} />}{help && <small>{help}</small>}</label>{gap && <Gap put={put} />}</div>;
}

function Gap({ put }: { put: (what: string) => void }) {
  const [open, setOpen] = useState(false), [what, setWhat] = useState(""), input = useRef<HTMLInputElement>(null), after = useAfter();
  const insert = () => { put(what); setWhat(""); setOpen(false); };
  return <div><button type="button" className="plain" aria-expanded={open} onClick={() => { setOpen(!open); if (!open) after(() => input.current?.focus()); }}>I am missing a fact</button>
    <div className="row gap" hidden={!open}><label className="field">What is missing?<input ref={input} maxLength={200} value={what} onChange={e => setWhat(e.target.value)} onKeyDown={e => { if (e.key === "Enter") { e.preventDefault(); insert(); } }} /></label><button type="button" onClick={insert}>Put it in the text</button></div></div>;
}

type Named = { id: string; name: string };
function Several({ name, all, has, may, set }: { name: string; all: Named[]; has: string[]; may: boolean; set: (all: string[]) => void }) {
  const select = useRef<HTMLSelectElement>(null), text = (x: string) => all.find(c => c.id === x)?.name ?? "One that is no longer there";
  return <><div className="row">{has.map(x => may ? <button key={x} type="button" className="chip" aria-label={`Remove ${text(x)}`} onClick={() => { set(has.filter(y => y !== x)); select.current?.focus(); }}>{text(x)}</button> : <span key={x} className="tag">{text(x)}</span>)}{!has.length && <span className="note">None</span>}</div>
    {may && <select ref={select} aria-label={`Add to ${name}`} value="" onChange={e => e.target.value && set([...has, e.target.value])}><option value="">Add one…</option>{all.filter(c => !has.includes(c.id)).map(c => <option key={c.id} value={c.id}>{c.name}</option>)}</select>}</>;
}

/** Rows of several texts: how each kind is read from the piece, and written in it. A row without its first text is not saved */
type Kind = { cells: string[]; add: string; read: (value: any) => string[][]; save: (rows: string[][]) => unknown };
const first = (rows: string[][]) => rows.filter(r => r[0].trim());
const KINDS: Record<string, Kind> = {
  map: { cells: ["Name", "Value"], add: "Add a line", read: x => Object.entries(x ?? {}).map(([k, v]) => [words(k), String(v)]), save: rows => Object.fromEntries(first(rows)) },
  relations: { cells: ["How", "With"], add: "Add a relation", read: x => (x ?? []).map((r: { verb: string; to: string }) => [r.verb, r.to]), save: rows => first(rows).filter(r => r[1]).map(r => ({ verb: r[0], to: r[1] })) },
  opening: { cells: ["Days, such as: mon, tue, wed", "From", "To", "Open on public holidays? yes or no"], add: "Add hours", read: x => (x ?? []).map((h: { days: string[]; from: string; to: string; holidays?: boolean }) => [h.days.join(", "), h.from, h.to, h.holidays ? "yes" : "no"]),
    save: rows => rows.filter(r => r.some(x => x.trim())).map(r => ({ days: r[0].split(/[\s,]+/).filter(Boolean), from: r[1], to: r[2], ...(/^y/i.test(r[3].trim()) ? { holidays: true } : {}) })) },
  source: { cells: ["Document or address", "Which sentence it proves", "What the source says"], add: "Add a source", read: x => typeof x === "string" ? [[x, "", ""]] : (x ?? []).map((s: { where: string; proves?: string; sentence?: string }) => [s.where, s.proves ?? "", s.sentence ?? ""]),
    save: rows => first(rows).map(r => Object.fromEntries([["where", r[0]], ["proves", r[1]], ["sentence", r[2]]].filter(x => x[1].trim()))) },
};
function Rows({ wanted, value, may, set, concepts }: { wanted: string; value: unknown; may: boolean; set: (value: unknown) => void; concepts: Named[] }) {
  const kind = KINDS[wanted], [rows, setRows] = useState(() => kind.read(value).map((cells, id) => ({ id, cells }))), box = useRef<HTMLDivElement>(null), more = useRef<HTMLButtonElement>(null), after = useAfter(), cells = kind.cells;
  const keep = (next: typeof rows) => { setRows(next); set(kind.save(next.map(r => r.cells))); };
  return <>{!rows.length && !may && <p className="note">None</p>}
    <div className="stack" ref={box}>{rows.map(row => <div key={row.id} className={`line cells-${cells.length}`}>{cells.map((text, n) => {
      const put = (x: string) => keep(rows.map(r => r === row ? { ...r, cells: r.cells.map((y, i) => i === n ? x : y) } : r));
      return <label key={text} className="field">{text}{wanted === "relations" && n === 1 ? <select value={row.cells[n]} onChange={e => put(e.target.value)}><option value="">Choose…</option>{concepts.map(c => <option key={c.id} value={c.id}>{c.name}</option>)}</select> : <input maxLength={2000} value={row.cells[n]} onChange={e => put(e.target.value)} />}</label>;
    })}{may && <button type="button" className="plain" aria-label={`Remove ${row.cells[0] || "this line"}`} onClick={() => { keep(rows.filter(r => r !== row)); more.current?.focus(); }}>Remove</button>}</div>)}</div>
    {may && <button type="button" ref={more} onClick={() => { setRows([...rows, { id: Math.max(-1, ...rows.map(r => r.id)) + 1, cells: cells.map(() => "") }]); after(() => box.current?.lastElementChild?.querySelector("input")?.focus()); }}>{kind.add}</button>}</>;
}

/** By country: what it changes there, or that the piece does not exist in it */
export function Countries({ w, p }: { w: Writing; p: Piece }) {
  const { body } = w.of(p), names = w.data.markets, codes = Object.keys(names), article = p.kind === "article", what = article ? "answer" : "text", exists = body.markets ?? codes, after = useAfter();
  const there = codes.filter(m => exists.includes(m)), own = there.filter(m => Object.keys(body.by_market?.[m] ?? {}).length);
  const redo = (m: string, work: () => void) => { work(); w.touched(p); after(() => go(`${p.kind}-${OWN}${m}`)); };
  const setExists = (m: string, on: boolean) => { body.markets = codes.filter(x => x === m ? on : exists.includes(x)); if (body.by_market) delete body.by_market[m]; };
  function country(m: string): ReactNode {
    const may = p.can.markets.includes(m), changes = body.by_market?.[m];
    if (!exists.includes(m)) return <><span className="tag">Does not exist here</span>{may && <div className="row"><button type="button" onClick={() => redo(m, () => setExists(m, true))}>Make it exist in {names[m]}</button></div>}</>;
    const start = (f: string) => redo(m, () => { body.by_market = { ...body.by_market, [m]: { ...changes, [f]: structuredClone(body[f] ?? "") } }; }), missing = p.fields.filter(f => f.name !== "source" && !(f.name in (changes ?? {})) && f.name in body), some = changes && !!Object.keys(changes).length;
    return <>{some ? <><span className="tag other">{article && "answer" in changes ? "Its own answer" : "Changes here"}</span>{p.fields.filter(f => f.name in changes || f.name === "source").map(f => <Field key={f.name} w={w} p={p} field={f} target={changes} may={may} path={OWN + m} />)}
        <p className="note">{Object.values(changes).some(v => v && typeof v === "object" && !Array.isArray(v)) ? "The lines that are not here come from the common ones." : `It replaces the general ${what} completely. If the general one changes tomorrow, ${names[m]} does not change by itself.`}</p></> : <span className="tag good">{article ? "Same answer" : "The same"}</span>}
      {may && <div className="row">{some && <button type="button" onClick={() => redo(m, () => { delete body.by_market![m]; })}>Go back to the common one</button>}
        {article ? !("answer" in (changes ?? {})) && <button type="button" onClick={() => start("answer")}>Give {names[m]} its own answer</button>
          : !!missing.length && <select aria-label={`Give ${names[m]} its own text`} value="" onChange={e => start(e.target.value)}><option value="">Give {names[m]} its own…</option>{missing.map(f => <option key={f.name} value={f.name}>{f.label}</option>)}</select>}
        <button type="button" className="plain" onClick={() => redo(m, () => setExists(m, false))}>It does not exist in {names[m]}</button></div>}</>;
  }
  return <section className="panel"><h2>By country</h2><p className="note">{!own.length && there.length === codes.length ? `The same ${what} in the ${codes.length} countries.` : `The common ${what} is used in ${there.length > own.length ? and(there.filter(m => !own.includes(m)).map(m => names[m])) : "no country"}.`}</p><About w={w} p={p} f="markets" />
    <dl className="facts countries">{codes.flatMap(m => [<dt key={m}>{names[m]}</dt>, <dd key={`${m} says`}><div className="stack tight" id={`${p.kind}-${OWN}${m}`} tabIndex={-1}>{country(m)}<About w={w} p={p} f={OWN + m} /></div></dd>])}</dl></section>;
}
