"use client";
// The map of topics: ?department= and ?page=. Nothing here calls a model.
import { useState } from "react";
import { Screen } from "@/frame/screen";
import type { Desk } from "@/lib/desk";
import { many, when } from "@/lib/words";
import { Crumbs, Table, useAct } from "@/parts/parts";
import { Ask, type Got, One, type Suggestion, Unready, useFollow, useOpened } from "@/parts/suggested";
import { To } from "@/parts/to";

type Look = { rule: "covers"; suggestion: Suggestion } | { rule: keyof typeof LOOK; a: string; b: string; with: { name: string } };
type Topic = { id: string; name: string; covers: string; articles: number; questions: number; phrases: number; look: Look[] };
type Department = { id: string; name: string; topics: number; without: number };
type Aside = { id: string; state: "later" | "fine"; says: string; by: string; at: string; reason?: string; can: boolean };
type Map = { departments: Department[]; department: string; page: number; size: number; total: number; rows: Topic[]; aside: Aside[]; write: boolean; made: boolean };
type At = { department?: string; page: number };

const LOOK = { overlap: "Overlaps with", same: "Fact repeated in", contradict: "Contradicts something in" };
const heading = (data: Map) => { const d = data.departments.find(x => x.id === data.department)!; return `${d.name}: ${many(d.topics, "topic")}${!d.topics ? "" : !d.without ? ", and all have some question" : d.topics === 1 ? ", and it has no question" : `, and ${d.without} ${d.without === 1 ? "has" : "have"} no question`}`; };

export default () => <Screen name="topics" load={async desk => {
  const asked = new URLSearchParams(location.search), at: At = { department: asked.get("department") || undefined, page: Math.max(0, Math.trunc(Number(asked.get("page"))) || 0) };
  return { at, first: await desk.call<Got<Map>>("topic_map", at).catch((e: Error) => ({ state: "error", error: e.message }) as Got<Map>) };
}}>{(desk, first) => <Topics desk={desk} {...first} />}</Screen>;

function Topics({ desk, at: begin, first }: { desk: Desk; at: At; first: Got<Map> }) {
  const [at, setAt] = useState(begin), { data: got, n, load } = useFollow<Map>(desk, "topic_map", begin, first), [last, setLast] = useState(first), { all: open, flip } = useOpened(n);
  if (got && got.state !== "error" && got !== last) setLast(got);      // if it fails, what there was says where one is
  const failed = got!.state === "error", data = failed ? last : got!, known = data.state !== "error", all = known ? data.departments : [], sum = (of: "topics" | "without") => all.reduce((n, d) => n + d[of], 0).toLocaleString("en-GB"), from = data.page * data.size;
  async function go(change: Partial<At>) {
    const next = { ...at, ...change }; setAt(next); desk.move("/topics", { department: next.department, page: next.page || "" });
    const now = await load(false, next); if (now) desk.say(now.state === "error" ? now.error! : heading(now));
  }
  const looks = (t: Topic) => {
    const all = t.look.map((x, k) => x.rule === "covers" ? <Ask key={k} open={open.includes(`${t.id} ${k}`)} flip={() => flip(`${t.id} ${k}`)}>The description falls short</Ask> : <To key={k} className="ask" href="/topics/compare" more={{ a: x.a, b: x.b }}>{LOOK[x.rule]} “{x.with.name}”</To>);
    if (!t.questions && !t.phrases) all.push(<span key="none" className="tag">Not tested</span>);
    if (data.state === "working") all.push(<span key="working" className="note">Being worked out</span>);
    return all.length ? <div className="stack tight">{all}</div> : <span className="note">Nothing</span>;
  };
  return <>
    <div><Crumbs><To href="/content">Content</To></Crumbs><div className="head"><div><h1>Topic map</h1><p className="note">The assistant chooses the topic by reading its name, its description and its concepts. If they cannot be told apart, it may open the wrong one.</p></div>
      <div className="row">{known && data.write && <To className="button main" href="/drafts/new" more={{ kind: "topic" }}>Add a topic</To>}</div></div></div>
    <div>{known && <dl className="metrics"><div><dt>topics</dt><dd>{sum("topics")}</dd></div><div><dt>without a test question</dt><dd>{sum("without")} of {sum("topics")}</dd></div></dl>}</div>
    <label className="field narrow">Department<select value={at.department ?? data.department} onChange={e => go({ department: e.target.value, page: 0 })}>{all.map(d => <option key={d.id} value={d.id}>{d.name} ({d.topics})</option>)}</select></label>
    <div className="stack">{failed ? <Unready data={got!} again={() => load(true)} /> : <>
      <h2>{heading(data)}</h2>{data.state === "failed" && <Unready data={data} again={() => load(true)} />}{data.made && <p className="note">Nobody has written topics for this company. These are made from its concepts.</p>}
      {data.rows.length ? <Table cls="topics" heads={["Topic", "What the assistant reads", "Articles", "Test questions and phrases", "What to look at"]} rows={data.rows.map(t => ({ key: t.id,
        cells: [<To href={`/content/topic/${encodeURIComponent(t.id)}`}>{t.name}</To>, t.covers, String(t.articles), [t.questions && many(t.questions, "question"), t.phrases && many(t.phrases, "phrase")].filter(Boolean).join(", ") || "None", looks(t)],
        under: open.filter(k => k.startsWith(`${t.id} `)).map(k => { const x = t.look[Number(k.slice(t.id.length + 1))]; return x?.rule === "covers" && <One desk={desk} x={x.suggestion} changed={() => load()} />; }) }))} />
        : <p>{from ? "There are no more topics here." : "This department has no topics."}</p>}
      {(data.total > data.size || !!from) && <div className="turn"><span className="note">{data.rows.length ? `${from + 1} to ${from + data.rows.length}` : "None"} of {data.total}</span>{!!from && <button type="button" onClick={() => go({ page: at.page - 1 })}>Previous</button>}{from + data.rows.length < data.total && <button type="button" onClick={() => go({ page: at.page + 1 })}>Next</button>}</div>}
      <p className="note">Not tested does not mean that it is wrong: it means that we do not know.</p></>}</div>
    <div>{known && !!data.aside.length && <details className="fold" key={n}><summary>Set aside ({data.aside.length})</summary><ul className="rows">{data.aside.map(x => <SetAside key={x.id} desk={desk} x={x} again={() => load()} />)}</ul></details>}</div>
  </>;
}

function SetAside({ desk, x, again }: { desk: Desk; x: Aside; again: () => Promise<unknown> }) {
  const { busy, run, wrong } = useAct();
  return <li className="row"><div><p>{x.says}</p><p className="note">{x.state === "fine" ? "It is fine as it is" : "Not now"}, said by {x.by}, {when(x.at)}.{x.reason && ` “${x.reason}”`}</p>{wrong}</div>
    {x.can && <div className="push"><button type="button" disabled={busy} onClick={() => run(async () => { await desk.call("suggestion_set", { id: x.id, state: "open", was: x.state }); desk.say("It is back."); await again(); })}>Bring it back</button></div>}</li>;
}
