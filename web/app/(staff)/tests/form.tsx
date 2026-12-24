"use client";
// How a test is written, for the page that corrects one and for the one that writes a new one: what a reply has to say, and the replies that it must accept and refuse.
import { useRef } from "react";
import { useAfter } from "@/parts/parts";

export type Unit = { id: string; name: string };
type Figure = { figure: number | null; unit?: string; words?: boolean };
type Condition = string | Figure | { any: (string | Figure)[] };
export type Body = { must?: Condition[]; must_not?: Condition[] };
const WAYS = { must: "It says", any: "It says one of these", must_not: "It does not say", none: "It does not say any of these" };
type Way = keyof typeof WAYS;
/** A condition while it is written. `known`: what each line was, for the figures that are not touched */
export type Row = { key: number; way: Way; what: "figure" | "words"; figure: string; unit: string; inWords: boolean; text: string; lines: string; known: Map<string, string | Figure> };
export type Example = { key: number; text: string; good: boolean };

let last = 0;      // each row needs a name of its own
const label = (c: string | Figure, units: Unit[]) => typeof c === "string" ? c : `${c.figure}${c.unit ? ` ${units.find(u => u.id === c.unit)?.name ?? c.unit}` : ""}${c.words === false ? " (only in figures)" : ""}`;
const several = (r: Row) => r.way === "any" || r.way === "none";

function row(side: "must" | "must_not", c: Condition, units: Unit[]): Row {
  const any = typeof c === "object" && "any" in c ? c.any : null, figure = typeof c === "object" && "figure" in c ? c : null;
  return { key: ++last, way: any ? side === "must" ? "any" : "none" : side, what: figure ? "figure" : "words", figure: figure ? String(figure.figure ?? "") : "", unit: figure?.unit || "", inWords: figure ? figure.words !== false : true,
    text: typeof c === "string" ? c : "", lines: any ? any.map(x => label(x, units)).join("\n") : "", known: new Map(any?.filter(x => typeof x === "object").map(x => [label(x, units), x])) };
}
export const rowsOf = (body: Body, units: Unit[]) => (["must", "must_not"] as const).flatMap(side => (body[side] || []).map(c => row(side, c, units)));
/** As the server wants them */
export function bodyOf(rows: Row[]) {
  const body: Required<Body> = { must: [], must_not: [] };
  for (const r of rows) body[r.way === "none" || r.way === "must_not" ? "must_not" : "must"].push(several(r) ? { any: r.lines.split("\n").map(x => x.trim()).filter(Boolean).map(x => r.known.get(x) ?? x) }
    : r.what === "words" ? r.text : { figure: r.figure === "" ? null : Number(r.figure), ...(r.unit ? { unit: r.unit } : {}), words: r.inWords });
  return body;
}

export function Conditions({ units, rows, set }: { units: Unit[]; rows: Row[]; set: (rows: Row[]) => void }) {
  const list = useRef<HTMLDivElement>(null), add = useRef<HTMLButtonElement>(null), after = useAfter(), change = (n: number, more: Partial<Row>) => set(rows.map((r, i) => i === n ? { ...r, ...more } : r));
  const way = (n: number, r: Row, to: Way) => change(n, { way: to, ...(!several(r) && !r.lines && r.what === "words" ? { lines: r.text } : {}) });
  return <div className="stack"><div className="stack" ref={list}>{!rows.length && <p className="note">It looks for nothing in what is said.</p>}{rows.map((r, n) => <fieldset key={r.key} className="condition boxed"><legend className="only-read">Condition {n + 1}</legend><div className="row">
      <label className="field">Condition<select value={r.way} onChange={e => way(n, r, e.target.value as Way)}>{Object.entries(WAYS).map(([k, name]) => <option key={k} value={k}>{name}</option>)}</select></label>
      {several(r) ? <label className="field grow">Words in the language of the reply, one way of saying it on each line<textarea rows={3} maxLength={4000} value={r.lines} onChange={e => change(n, { lines: e.target.value })} /></label> : <>
        <label className="field">What<select value={r.what} onChange={e => change(n, { what: e.target.value as Row["what"] })}><option value="figure">A figure</option><option value="words">Words</option></select></label>
        {r.what === "figure" ? <><label className="field short">Figure<input type="number" min={0} step="any" value={r.figure} onChange={e => change(n, { figure: e.target.value })} /></label>
            <label className="field">Unit<select value={r.unit} onChange={e => change(n, { unit: e.target.value })}><option value="">No unit</option>{units.map(u => <option key={u.id} value={u.id}>{u.name}</option>)}</select></label>
            <label className="check"><input type="checkbox" checked={r.inWords} onChange={e => change(n, { inWords: e.target.checked })} />In figures or in words</label></>
          : <label className="field grow">Words in the language of the reply<input maxLength={200} value={r.text} onChange={e => change(n, { text: e.target.value })} /></label>}</>}
      <button type="button" className="plain" aria-label={`Remove condition ${n + 1}`} onClick={() => { set(rows.filter((_, i) => i !== n)); after(() => (list.current?.querySelector("select") ?? add.current)?.focus()); }}>Remove</button></div></fieldset>)}</div>
    <div className="row"><button type="button" ref={add} onClick={() => { set([...rows, row("must", { figure: null, words: true }, units)]); after(() => list.current?.lastElementChild?.querySelector("select")?.focus()); }}>Add a condition</button></div></div>;
}

/** What the server says of an example */
export type Told = { text: string; good: boolean; passes: boolean; right: boolean; why: string[] };
const same = (a: string, b: string) => a.trim().split(/\s+/).join(" ").toLowerCase() === b.trim().split(/\s+/).join(" ").toLowerCase();
export const examplesOf = (all: { text: string; good: boolean }[]): Example[] => all.map(({ text, good }) => ({ key: ++last, text, good }));
/** One more, if it is not there already */
export const withOne = (all: Example[], text: string, good: boolean) => all.some(r => r.text && same(r.text, text)) ? all : [...all, { key: ++last, text, good }];

/** The replies that the test must accept and refuse. `told`: what is said of each one, beside it. `made`: the wrong ones that the server has made */
export function Examples({ rows, set, told, made }: { rows: Example[]; set: (rows: Example[]) => void; told: Told[]; made: string[] }) {
  const list = useRef<HTMLOListElement>(null), good = useRef<HTMLButtonElement>(null), after = useAfter(), change = (n: number, more: Partial<Example>) => set(rows.map((r, i) => i === n ? { ...r, ...more } : r));
  const add = (isGood: boolean) => { set(withOne(rows, "", isGood)); after(() => list.current?.lastElementChild?.querySelector("textarea")?.focus()); };
  return <div className="stack"><ol className="attempts" ref={list}>{rows.map((r, n) => { const x = told.find(y => y.good === r.good && same(y.text, r.text)); return <li key={r.key} className="example">
      <label className="field">Example {n + 1}<select value={r.good ? "good" : "bad"} onChange={e => change(n, { good: e.target.value === "good" })}><option value="good">Must pass</option><option value="bad">Must fail</option></select></label>
      <div className="stack tight"><label className="field">Reply<textarea rows={r.text.length > 160 ? 4 : 2} maxLength={6000} value={r.text} onChange={e => change(n, { text: e.target.value })} /></label>
        <div className="row"><div className="row" aria-live="polite">{x && <><span className={`tag ${x.right ? "good" : "bad"}`}>{x.passes ? "Passes" : "Fails"}</span><span className="note">{x.right ? x.why.join(" ") : x.good ? `It should pass. ${x.why.join(" ")}` : "It should fail."}</span></>}</div>
          <button type="button" className="plain" aria-label={`Remove example ${n + 1}`} onClick={() => { set(rows.filter((_, i) => i !== n)); after(() => (list.current?.querySelector("select") ?? good.current)?.focus()); }}>Remove</button></div></div></li>; })}</ol>
    <div className="stack">{!!made.length && <><p className="note">Wrong replies made from the good one, with another figure or another unit:</p><ul className="rows">{made.map(x => <li key={x} className="row"><span className="said-text">{x}</span><button type="button" onClick={() => set(withOne(rows, x, false))}>Add it as a bad one</button></li>)}</ul></>}</div>
    <div className="row"><button type="button" ref={good} onClick={() => add(true)}>Add a good reply</button><button type="button" onClick={() => add(false)}>Add a bad one</button></div></div>;
}
