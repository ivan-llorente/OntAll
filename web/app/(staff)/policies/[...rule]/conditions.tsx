"use client";
// What the code checks: a line for each condition, with the datum, how it is compared and with what.
import { capital } from "@/lib/words";
import { useAfter } from "@/parts/parts";
import type { Condition, Datum, Rule, Value } from "./shared";

const HOW: Record<string, string> = { "=": "is", "!=": "is not", "<=": "is at most", ">=": "is at least", in: "is one of" };
const begin = (x: Datum): Value => x.type === "number" ? 0 : x.type === "yesno" ? false : x.choices ? x.choices[0].id : "";
const same = (a: unknown, b: unknown) => JSON.stringify(a) === JSON.stringify(b);

/** `turn` changes when what is on the page is put aside for what the server has */
export function Conditions({ data, field, all, set, turn }: { data: Rule; field: string; all: Condition[]; set: (all: Condition[]) => void; turn: number }) {
  const before: Condition[] | undefined = data.fields[field].before, after = useAfter(), focus = (id: string) => after(() => document.getElementById(id)?.focus()), known = Object.entries(data.data);
  const one = (about: Datum | undefined, x: unknown) => typeof x === "boolean" ? x ? "yes" : "no" : about?.choices?.find(y => y.id === x)?.name ?? data.data[String(x)]?.name ?? String(x);
  const says = ([k, , x]: Condition) => Array.isArray(x) ? x.map(y => one(data.data[k], y)).join(", ") : one(data.data[k], x);
  function add() { const [k, x] = known.find(([k, x]) => !x.unseen && !all.some(y => y[0] === k)) ?? known[0]; set([...all, [k, x.how[0], begin(x)]]); focus(`c-${all.length}-thing`); }
  function was(c: Condition) {
    const old = before?.find(x => x[0] === c[0]), equal = old && same(old, c);
    return equal ? data.draft?.changed ? "As before" : "" : old ? `Before: ${HOW[old[1]]} ${says(old)}` : before ? "New" : "";
  }
  return <div className="stack tight"><h3>What the code checks</h3>
    {all.length ? <ul className="rows">{all.map((c, n) => <Line key={`${turn} ${all.length} ${n}`} data={data} c={c} n={n} was={was(c)} set={next => set(all.map((x, i) => i === n ? next : x))} remove={() => { set(all.filter((_, i) => i !== n)); focus("c-add"); }} />)}</ul> : <p>Nothing is checked here.</p>}
    {before?.filter(x => !all.some(y => y[0] === x[0])).map(x => <p key={x[0]} className="note">Removed: {data.data[x[0]]?.name ?? x[0]} {HOW[x[1]]} {says(x)}</p>)}
    {data.can && <div className="row"><button type="button" id="c-add" onClick={add}>Add a condition</button></div>}
    <p className="from"><b>In words, as it is saved: </b>{data.words.now}</p>{data.words.before !== data.words.now && <p className="note">Before: {data.words.before}</p>}</div>;
}

function Line({ data, c, n, was, set, remove }: { data: Rule; c: Condition; n: number; was: string; set: (c: Condition) => void; remove: () => void }) {
  const [thing, how, value] = c, about = data.data[thing] ?? { name: thing, type: "text", how: ["="] }, off = !data.can, number = about.type === "number", put = (x: Value) => set([thing, how, x]);
  const others = number ? Object.entries(data.data).filter(([k, x]) => x.type === "number" && k !== thing) : [], datum = typeof value === "string" && number;      // it is compared with another datum
  const compare = (next: string) => set([thing, next, next === "in" ? Array.isArray(value) ? value : value === "" ? [] : [value as string] : Array.isArray(value) ? value[0] ?? begin(about) : value]);
  const given = { id: `c-${n}-value`, disabled: off }, name = `${thing} ${how}`;
  const typed = (x: string): Value => number ? x === "" ? null : Number(x) : how === "in" ? x.split(",").map(y => y.trim()).filter(Boolean) : x;
  return <li className="condition"><div className="row">
    <label className="field grow">Datum<select id={`c-${n}-thing`} disabled={off} value={thing} onChange={e => { const a = data.data[e.target.value]; set([e.target.value, a.how[0], begin(a)]); }}>{Object.entries(data.data).filter(([k, x]) => !x.unseen || k === thing).map(([k, x]) => <option key={k} value={k}>{capital(x.name)}</option>)}</select></label>
    <label className="field">Comparison<select id={`c-${n}-how`} disabled={off} value={how} onChange={e => compare(e.target.value)}>{about.how.map(x => <option key={x} value={x}>{HOW[x]}</option>)}</select></label>
    {!!others.length && <label className="field">With<select id={`c-${n}-against`} disabled={off} value={datum ? value as string : ""} onChange={e => put(e.target.value || 0)}><option value="">A number</option>{others.map(([k, x]) => <option key={k} value={k}>{capital(x.name)}</option>)}</select></label>}
    {!datum && (how === "in" && about.choices ? <fieldset><legend>Value</legend><div className="row">{about.choices.map(x => { const all = value as string[]; return <label key={x.id} className="check"><input type="checkbox" disabled={off} checked={all.includes(x.id)} onChange={e => put(about.choices!.map(y => y.id).filter(y => y === x.id ? e.target.checked : all.includes(y)))} />{capital(x.name)}</label>; })}</div></fieldset>
      : <label className="field short">Value{about.type === "yesno" ? <select {...given} value={String(value)} onChange={e => put(e.target.value === "true")}><option value="true">Yes</option><option value="false">No</option></select>
        : about.choices ? <select {...given} value={value as string} onChange={e => put(e.target.value)}>{about.choices.map(x => <option key={x.id} value={x.id}>{capital(x.name)}</option>)}</select>
        : <input key={name} {...given} {...(number ? { type: "number", step: "any", required: true } : { maxLength: 200 })} defaultValue={Array.isArray(value) ? value.join(", ") : String(value ?? "")} onChange={e => put(typed(e.target.value))} />}</label>)}
    {!off && <button type="button" className="plain" onClick={remove}>Remove</button>}</div>
    {was && <p className="note">{was}</p>}</li>;
}
