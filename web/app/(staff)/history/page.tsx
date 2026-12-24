"use client";
// All that has reached customers, the last one first: /history, with ?department=, ?person=, ?from=, ?to= and ?page=. Each publication opens its pieces.
import { useEffect, useRef, useState } from "react";
import { Screen } from "@/frame/screen";
import type { Desk, Refused } from "@/lib/desk";
import { many, moment, sort } from "@/lib/words";
import { Wrong } from "@/parts/parts";
import { To } from "@/parts/to";

type Filters = Record<"department" | "person" | "from" | "to", string>;
type Publication = { id: number; draft?: number; title?: string; who: string; in_use: boolean; at: string; release: number; reason?: string; pieces: number };
type List = { publications: Publication[]; total: number; size: number; filtered: boolean; departments: { id: string; name: string }[]; people: { id: string; name: string }[] };
type Piece = { kind: string; id: string; name: string; version: number; what: string[] };
const NONE: Filters = { department: "", person: "", from: "", to: "" };
const get = (desk: Desk, filters: Filters, page: number) => desk.call<List>("history_list", { ...Object.fromEntries(Object.entries(filters).filter(([, v]) => v)), page });

export default function History() {
  return <Screen name="history" load={async desk => {
    const asked = new URLSearchParams(location.search), filters = Object.fromEntries(Object.keys(NONE).map(k => [k, asked.get(k) ?? ""])) as Filters, page = Math.max(0, Number(asked.get("page")) || 0);
    try { return { filters, page, first: await get(desk, filters, page), wrong: "" }; } catch (e) {     // the address may bring a filter that makes no sense
      if ((e as Refused).status !== 400) throw e;
      return { filters: NONE, page: 0, first: await get(desk, NONE, 0), wrong: `${(e as Error).message} The filters of the address were removed.` };
    }
  }}>{(desk, data) => <All desk={desk} {...data} />}</Screen>;
}

function All({ desk, first, ...begin }: { desk: Desk; first: List; filters: Filters; page: number; wrong: string }) {
  const [filters, setFilters] = useState(begin.filters), [shown, setShown] = useState({ got: first, page: begin.page, department: begin.filters.department }), [wrong, setWrong] = useState(begin.wrong), turn = useRef(0);
  async function look(filters: Filters, page: number) {
    const now = ++turn.current;
    setFilters(filters); setWrong("");
    try {
      const got = await get(desk, filters, page);
      if (now !== turn.current || !desk.alive()) return;
      setShown({ got, page, department: filters.department }); desk.move("/history", { ...filters, page }); desk.say(many(got.total, "publication"));
    } catch (e) { if (now === turn.current) setWrong((e as Error).message); }
  }
  const change = (k: keyof Filters) => (e: { target: { value: string } }) => look({ ...filters, [k]: e.target.value }, 0);
  const { got, page } = shown, pages = Math.ceil(got.total / got.size);
  return <>
    <div className="head"><div><h1>History</h1><p className="note">Everything that has reached customers: changes signed here, and what was loaded or restored from the terminal.</p></div></div>
    <form className="row filters" onSubmit={e => e.preventDefault()}>
      <label className="field">Department<select value={filters.department} onChange={change("department")}><option value="">All</option>{first.departments.map(d => <option key={d.id} value={d.id}>{d.name}</option>)}</select></label>
      <label className="field">Written or signed by<select value={filters.person} onChange={change("person")}><option value="">Anybody</option>{first.people.map(p => <option key={p.id} value={p.id}>{p.name}</option>)}</select></label>
      <label className="field">From<input type="date" value={filters.from} onChange={change("from")} /></label>
      <label className="field">Until<input type="date" value={filters.to} onChange={change("to")} /></label>
    </form>
    <Wrong>{wrong}</Wrong>
    <div className="stack">{got.publications.length ? <>
      <ul className="rows">{got.publications.map(p => <Row key={p.id} p={p} desk={desk} department={shown.department} />)}</ul>
      {pages > 1 && <div className="row">
        {page > 0 && <button type="button" onClick={() => look(filters, page - 1)}>Later ones</button>}
        <span className="note">Page {page + 1} of {pages}</span>
        {page + 1 < pages && <button type="button" onClick={() => look(filters, page + 1)}>Earlier ones</button>}
      </div>}
    </> : <div className="empty">
      <p>{got.filtered ? "Nothing with these filters." : page ? "There is nothing on this page." : "Nothing has been published yet."}</p>
      {got.filtered ? <button type="button" onClick={() => look(NONE, 0)}>Remove the filters</button> : page > 0 && <button type="button" onClick={() => look(NONE, 0)}>See the last ones</button>}
    </div>}</div>
  </>;
}

const Row = ({ p, desk, department }: { p: Publication; desk: Desk; department: string }) => <li className="stack tight">
  <div className="row found">
    <h3>{p.draft && p.title ? <To href={`/reviews/${p.draft}`}>{p.title}</To> : p.who}</h3>
    {p.in_use && <span className="tag good">In use</span>}
    <span className="note push">{moment(p.at)}</span>
  </div>
  <p className="note">{[p.draft ? p.who : p.title && `“${p.title}”`, `Release ${p.release}.`].filter(Boolean).join(" ")}</p>
  {p.reason && <p>“{p.reason}”</p>}
  {p.pieces ? <Pieces key={department} p={p} desk={desk} department={department} /> : <p className="note">No piece changed.</p>}
</li>;

function Pieces({ p, desk, department }: { p: Publication; desk: Desk; department: string }) {     // they come when it is opened, a page at a time
  const [all, setAll] = useState<Piece[]>([]), [total, setTotal] = useState<number | null>(null), [failed, setFailed] = useState(""), busy = useRef(false), list = useRef<HTMLUListElement>(null), next = useRef(-1);
  useEffect(() => { if (next.current >= 0) { list.current?.querySelectorAll("a")[next.current]?.focus(); next.current = -1; } }, [all]);
  async function more() {
    if (busy.current) return;
    busy.current = true; setFailed("");
    try {
      const got = await desk.call<{ pieces: Piece[]; total: number }>("history_pieces", { publication: p.id, page: Math.floor(all.length / 100), ...(department ? { department } : {}) });
      if (all.length) next.current = all.length;
      setAll([...all, ...got.pieces]); setTotal(got.total);
    } catch (e) { setFailed((e as Error).message); desk.say((e as Error).message); }
    busy.current = false;
  }
  return <details className="fold" onToggle={e => { if (e.currentTarget.open && total === null && !failed) more(); }}>
    <summary>{many(p.pieces, "piece")}</summary>
    <div className="stack tight">
      {!!all.length && <ul className="rows" ref={list}>{all.map(x => <li key={`${x.kind} ${x.id}`} className="row found"><To href={`/versions/${x.kind}/${encodeURIComponent(x.id)}`}>{x.name}</To><span className="note">{sort(x.kind)}, version {x.version}: {x.what.join(", ")}</span></li>)}</ul>}
      {failed ? <div className="stack tight"><p className="wrong">{failed}</p><button type="button" onClick={more}>Try again</button></div>
        : total !== null && all.length < total && <button type="button" onClick={more}>{`Show more, ${all.length} of ${total}`}</button>}
    </div>
  </details>;
}
