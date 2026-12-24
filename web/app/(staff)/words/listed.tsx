"use client";
// A list that is searched and filtered in the page, a part at a time. The filters are in the address.
import { type ReactNode, useEffect, useRef, useState } from "react";
import type { Desk } from "@/lib/desk";
import { many } from "@/lib/words";
import { Table, useAfter } from "@/parts/parts";

const FIRST = 60;     // rows until somebody asks for all
export const plain = (x: string) => x.toLowerCase().normalize("NFD").replace(/\p{M}/gu, "");
export type Values = Record<string, string>;
/** `choices`: what can be chosen, the first one for all. Without them it is a box to search */
type Filter = { key: string; label: string; choices?: [string, string][] };
type Given<T> = { desk: Desk; all: T[]; one: string; none: string; cls: string; filters: Filter[]; fits: (x: T, by: Values) => boolean; heads: (by: Values) => string[]; row: (x: T, by: Values) => ReactNode[] };

export function Listed<T extends { id: string }>({ desk, all, one, none, cls, filters, fits, heads, row }: Given<T>) {
  const [by, setBy] = useState<Values>(() => { const asked = new URLSearchParams(location.search); return Object.fromEntries(filters.map(({ key, choices }) => { const v = asked.get(key) || ""; return [key, choices && !choices.some(c => c[0] === v) ? "" : v]; })); });
  const [shown, setShown] = useState(FIRST), rows = useRef<HTMLDivElement>(null), timer = useRef<ReturnType<typeof setTimeout>>(undefined), after = useAfter();
  const count = (n: number) => `${many(n, one)}${n === all.length ? "" : ` of ${all.length}`}`, found = all.filter(x => fits(x, by));
  useEffect(() => () => clearTimeout(timer.current), []);
  function change(next: Values) {
    setBy(next); setShown(FIRST); desk.move(location.pathname, next);
    clearTimeout(timer.current); timer.current = setTimeout(() => desk.say(count(all.filter(x => fits(x, next)).length)), 600);      // once they stop typing
  }
  return <>
    <form className="row filters" onSubmit={e => e.preventDefault()}>{filters.map(({ key, label, choices }) => { const given = { value: by[key], onChange: (e: { target: { value: string } }) => change({ ...by, [key]: e.target.value }) };
      return <label key={key} className="field">{label}{choices ? <select {...given}>{choices.map(([value, text]) => <option key={value} value={value}>{text}</option>)}</select> : <input type="search" maxLength={100} {...given} />}</label>; })}</form>
    <p className="note">{count(found.length)}</p>
    <div className="stack" ref={rows}>{found.length ? <Table cls={cls} heads={heads(by)} rows={found.slice(0, shown).map(x => ({ key: x.id, cells: row(x, by) }))} />
      : <div className="empty"><p>{all.length ? "Nothing with these filters." : none}</p>{!!all.length && <button type="button" onClick={() => change(Object.fromEntries(filters.map(f => [f.key, ""])))}>Remove the filters</button>}</div>}
      {found.length > shown && <button type="button" onClick={() => { const from = shown; setShown(Infinity); after(() => rows.current?.querySelectorAll("tbody tr")[from]?.querySelector("a")?.focus()); }}>Show all {found.length}</button>}</div></>;
}
