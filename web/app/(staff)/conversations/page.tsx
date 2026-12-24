"use client";
// The conversations with customers: /conversations finds one, with what is looked for in the address.
// What is personal has already been hidden by the server: what this page does not show, it does not have.
import { useRef, useState } from "react";
import { Screen } from "@/frame/screen";
import type { Desk, Refused } from "@/lib/desk";
import { many, when } from "@/lib/words";
import { useExporter } from "@/parts/exporter";
import { useAfter, Wrong } from "@/parts/parts";
import { To } from "@/parts/to";
import { Ended, LOST, type Row } from "./result";

const FILTERS = [["number", "Number of the case"], ["piece", "Piece used"], ["action", "Action"], ["rule", "Rule that decided"], ["result", "Result"], ["person", "Passed to a person"], ["market", "Country"], ["language", "Language"], ["from", "From"], ["to", "Until"]] as const;
type Filter = (typeof FILTERS)[number][0];
type Asked = { filters: Partial<Record<Filter, string>>; tests: boolean; page: number };
type Named = { id: string; name: string }[];
type List = { conversations: Row[]; total: number; size: number; any: boolean; masked: boolean; accesses: boolean; actions: Named; rules: Named; results: Record<string, string>; markets: Record<string, string>; languages: Record<string, string> };
type Seen = { accesses: { by: string; what: string; number: number; at: string; case: string; reason: string }[]; total: number; people: Named };

const get = (desk: Desk, { filters, tests, page }: Asked) => desk.call<List>("trace_list", { ...Object.fromEntries(Object.entries(filters).filter(([, v]) => v)), ...(tests ? { tests: true } : {}), page });

export default () => <Screen name="conversations" load={async desk => {
  const search = new URLSearchParams(location.search), asked: Asked = { filters: Object.fromEntries(FILTERS.map(([k]) => [k, search.get(k) ?? ""])), tests: search.get("tests") === "1", page: Math.max(0, Number(search.get("page")) || 0) };
  let begin = asked, wrong = "", first: List;
  try { first = await get(desk, asked); } catch (e) {     // the address may bring a filter that makes no sense
    if ((e as Refused).status !== 400) throw e;
    begin = { ...asked, filters: {}, page: 0 }; first = await get(desk, begin); wrong = `${(e as Error).message} The filters of the address were removed.`;
  }
  return { begin, wrong, first, seen: first.accesses ? await desk.call<Seen>("trace_accesses", { page: 0 }) : null };
}}>{(desk, data) => <Find desk={desk} {...data} />}</Screen>;

function Find({ desk, first, seen, ...before }: { desk: Desk; first: List; begin: Asked; wrong: string; seen: Seen | null }) {
  const [asked, setAsked] = useState(before.begin), [shown, setShown] = useState({ got: first, asked: before.begin }), [wrong, setWrong] = useState(before.wrong), [typed, setTyped] = useState(before.begin.filters), turn = useRef(0);
  async function look(next: Asked) {
    const now = ++turn.current;
    setAsked(next); setTyped(next.filters); setWrong("");
    try {
      const got = await get(desk, next);
      if (now !== turn.current || !desk.alive()) return;
      setShown({ got, asked: next }); desk.move("/conversations", { ...next.filters, page: next.page || "", tests: next.tests ? "1" : "" }); desk.say(many(got.total, "conversation"));
    } catch (e) { if (now === turn.current) setWrong((e as Error).message); }
  }
  const choose = (k: Filter, value: string) => { if (value !== (asked.filters[k] ?? "")) look({ ...asked, filters: { ...asked.filters, [k]: value }, page: 0 }); };
  const choices: Partial<Record<Filter, [string, string][]>> = { action: first.actions.map(x => [x.id, x.name]), rule: first.rules.map(x => [x.id, x.name]), result: Object.entries(first.results), person: [["yes", "Yes"], ["no", "No"], ["lost", LOST]], market: Object.entries(first.markets), language: Object.entries(first.languages) };
  const { got } = shown, { page, tests } = shown.asked, pages = Math.ceil(got.total / got.size), some = Object.values(shown.asked.filters).some(Boolean);
  return <>
    <div className="head"><div><h1>Conversations</h1><p className="note">{first.masked ? "What was said and what happened inside, with personal data hidden. A conversation is found by the number of its case, never by the customer's name." : "The conversations of the cases that you handle."}</p></div></div>
    <form className="row filters finder" onSubmit={e => { e.preventDefault(); (document.activeElement as HTMLElement | null)?.blur(); }}>
      {FILTERS.map(([k, name]) => <label key={k} className="field">{name}{choices[k]
        ? <select value={asked.filters[k] ?? ""} onChange={e => choose(k, e.target.value)}><option value="">All</option>{choices[k]!.map(([v, text]) => <option key={v} value={v}>{text}</option>)}</select>
        : k === "from" || k === "to" ? <input type="date" value={asked.filters[k] ?? ""} onChange={e => choose(k, e.target.value)} />
        : <input type="search" maxLength={100} value={typed[k] ?? ""} onChange={e => { setTyped({ ...typed, [k]: e.target.value }); if (!e.target.value) choose(k, ""); }} onBlur={e => choose(k, e.target.value.trim())} onKeyDown={e => { if (e.key === "Enter") choose(k, e.currentTarget.value.trim()); }} />}</label>)}
      <label className="check"><input type="checkbox" checked={asked.tests} onChange={e => look({ ...asked, tests: e.target.checked, page: 0 })} />Show tests</label>
    </form>
    <Wrong>{wrong}</Wrong>
    <div className="stack">{got.conversations.length ? <>
      <ul className="rows">{got.conversations.map(r => <li key={r.number} className="row found">
        <To href={`/conversations/${r.number}`}>{r.cases.length ? `Case ${r.cases.join(", ")}` : `Conversation ${r.number}`}</To><Ended r={r} />
        {r.lost && <span className="tag bad">{LOST}</span>}{r.test && <span className="tag">Test</span>}{r.agent && <span className="tag">Human agent</span>}
        <span className="note">{[r.action, r.country, r.language].filter(Boolean).join(". ")}</span><span className="note push">{when(r.at)}</span>
      </li>)}</ul>
      {pages > 1 && <div className="row">
        {page > 0 && <button type="button" onClick={() => look({ ...asked, page: page - 1 })}>Later ones</button>}
        <span className="note">Page {page + 1} of {pages}</span>
        {page + 1 < pages && <button type="button" onClick={() => look({ ...asked, page: page + 1 })}>Earlier ones</button>}
      </div>}
    </> : <div className="empty">
      <p>{some ? "No conversation with these filters." : page ? "There is nothing on this page." : got.masked ? got.any && !tests ? "Nobody has talked to the chat yet, apart from tests." : "Nobody has talked to the chat yet." : "None of your cases has a conversation yet."}</p>
      {(some || page > 0) && <button type="button" onClick={() => look({ ...asked, filters: {}, page: 0 })}>{some ? "Remove the filters" : "See the last ones"}</button>}
    </div>}</div>
    {seen && <Control desk={desk} first={seen} />}
  </>;
}

/** For independent control: who has seen what, and the permissions of a person in a file */
function Control({ desk, first }: { desk: Desk; first: Seen }) {
  const [all, setAll] = useState(first.accesses), [total, setTotal] = useState(first.total), [person, setPerson] = useState(first.people[0]?.id ?? ""), [failed, setFailed] = useState(""), list = useRef<HTMLUListElement>(null), after = useAfter();
  const { file, wrong } = useExporter(desk, { what: "person", person }, "Export their permissions");
  async function more() {
    try { const got = await desk.call<Seen>("trace_accesses", { page: Math.floor(all.length / 30) }); after(() => list.current?.querySelectorAll("a")[all.length]?.focus()); setAll([...all, ...got.accesses]); setTotal(got.total); setFailed(""); } catch (e) { setFailed((e as Error).message); }
  }
  return <section className="panel">
    <h2>Who has seen a hidden datum</h2>
    <div className="stack">
      {total ? <ul className="rows" ref={list}>{all.map((a, n) => <li key={n} className="stack tight"><div className="row found"><b>{a.by}</b>{a.what}<To href={`/conversations/${a.number}`}>Conversation {a.number}</To><span className="note push">{when(a.at)}</span></div><p className="note">Case {a.case}. “{a.reason}”</p></li>)}</ul> : <p className="note">Nobody has seen a hidden datum.</p>}
      {all.length < total && <button type="button" className="more" onClick={more}>{`Show more, ${all.length} of ${total}`}</button>}
    </div>
    <h2>The permissions of a person</h2>
    <div className="row filters"><label className="field">Person<select value={person} onChange={e => setPerson(e.target.value)}>{first.people.map(p => <option key={p.id} value={p.id}>{p.name}</option>)}</select></label>{file}</div>
    {failed ? <Wrong>{failed}</Wrong> : wrong}
  </section>;
}
