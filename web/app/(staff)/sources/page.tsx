"use client";
// The company's documents, how much each one weighs and what came out of it, with the topics where there is something to do.
import { useState } from "react";
import { Screen } from "@/frame/screen";
import type { Desk } from "@/lib/desk";
import { many } from "@/lib/words";
import { Fold, Table } from "@/parts/parts";
import { To } from "@/parts/to";
import { day, Figures, Meanings, review, type Standing, Stands, type Weight, WEIGHTS, where } from "./shared";

type Source = { id: number; name: string; department: string; kind: string; pages?: number; passages: number; internal: boolean; weight?: Weight; standing: Standing; language: string; markets: string[]; updated: string; pieces: number };
type List = { sources: Source[]; departments: { id: string; name: string }[]; department?: string; add: boolean };
type Topic = { id: string; name: string; department: string; state: "published" | "review" | "none"; phrases: number; tickets: number; todo: boolean; says: string };
type Data = { list: List; left: { total: number; counts: { loose: number }; asked_you: number }; topics: Topic[]; first: string };
const HOME = "/sources", FIRST = 12;

export default () => <Screen name="sources" load={async (desk): Promise<Data> => {
  const [list, left, queue] = await Promise.all([desk.call<List>("source_list"), desk.call("loose_count"), desk.call<{ topics: Topic[] }>("topic_queue")]), asked = new URLSearchParams(location.search).get("department");
  return { list, left, topics: queue.topics, first: asked && (asked === "all" || list.departments.some(d => d.id === asked)) ? asked : list.department || "all" };
}}>{(desk, data) => <Sources desk={desk} {...data} />}</Screen>;

function Sources({ desk, list, left, topics, first }: Data & { desk: Desk }) {
  const [picked, setPicked] = useState(first), team = picked === "all" ? null : picked, called = (id: string | null) => list.departments.find(d => d.id === id)?.name, title = (id: string) => `The sources of ${called(id) ?? desk.companyName}`;
  const mine = list.sources.filter(s => !team || s.department === team), of = (...x: Standing[]) => mine.filter(s => x.includes(s.standing)).length;
  return <>
    <div className="head"><div><h1>{title(picked)}</h1><p className="note">You say which source rules. The AI never decides it.</p></div>{list.add && <To className="button main" href={`${HOME}/new`}>Add a source</To>}</div>
    {!!left.total && <p><To href={`${HOME}/loose`}>{many(left.counts.loose, "passage")} without a place</To> of {left.total.toLocaleString("en-GB")}{!!left.asked_you && `. Somebody asks you about ${left.asked_you}`}</p>}
    <label className="field narrow">Department<select value={picked} onChange={e => { const to = e.target.value; setPicked(to); desk.move(HOME, { department: to }); desk.say(title(to)); }}><option value="all">All departments</option>{list.departments.map(d => <option key={d.id} value={d.id}>{d.name}</option>)}</select></label>
    {!!mine.length && <Figures all={[[mine.length, mine.length === 1 ? "source" : "sources"], [of("in_use"), "in use"], [of("waiting"), "waiting for their weight"], [of("expired", "replaced"), "no longer valid or replaced"]]} />}
    <div className="columns">
      <div className="stack wide">{mine.length ? <Table cls="sources" heads={["Source", "Weight", "Language and countries", "Last change", "What came out of it"]} rows={mine.map(s => ({ key: s.id, cells: [
          <><To href={`${HOME}/${s.id}`}>{s.name}</To><div className="note small">{[s.kind, s.pages ? many(s.pages, "page") : many(s.passages, "passage"), !team && (called(s.department) ?? s.department), s.internal && "Internal"].filter(Boolean).join(" · ")}</div></>,
          <div key="weight"><div>{s.weight ? WEIGHTS[s.weight][0] : "Not said yet"}</div><Stands now={s.standing} /></div>, `${s.language}. ${where(s.markets)}`, day(s.updated), s.pieces ? many(s.pieces, "piece") : <span className="note">Nothing yet</span>] }))} />
        : <div className="empty"><h2>There are no sources yet</h2><p>Add the documents where this knowledge is written: terms, manuals, pages, tables or emails.</p>{list.add && <To className="button" href={`${HOME}/new`} more={{ department: team }}>Add a source</To>}</div>}
        <p className="note">The chat does not search in these documents. Their passages are turned into pieces, and somebody signs them.</p></div>
      <aside className="stack wide"><Start topics={topics.filter(t => !team || t.department === team)} /><Meanings /></aside></div></>;
}

/** The topics that customers ask about most, and what is missing in each one */
function Start({ topics }: { topics: Topic[] }) {
  const of = (x: Topic["state"]) => topics.filter(t => t.state === x).length, todo = topics.find(t => t.todo);
  const rows = (all: Topic[]) => <ol className="rows start">{all.map(t => <li key={t.id} className="stack tight"><div className="row"><To href={review(t.id)}>{t.name}</To><span className="note small push">{many(t.phrases, "phrase")}{!!t.tickets && `, ${many(t.tickets, "ticket")}`}</span></div><span className={t.todo ? "tag wait" : "note small"}>{t.says}</span></li>)}</ol>;
  return <section className="panel"><h2>Where to start</h2>{!topics.length ? <p className="note">This department has no topics yet.</p> : <>
    <p>{many(topics.length, "topic")}: {of("published")} published, {of("review")} in review, {of("none")} not started.</p>{todo && <div className="row"><To className="button" href={review(todo.id)}>Go to the first with something to do</To></div>}
    {rows(topics.slice(0, FIRST))}{topics.length > FIRST && <Fold title={many(topics.length - FIRST, "more topic")}>{rows(topics.slice(FIRST))}</Fold>}
    <p className="note small">Ordered by the test phrases of each topic and the tickets that name what it is about. It does not count real conversations yet. Open one to turn into pieces what the documents say about it.</p></>}</section>;
}
