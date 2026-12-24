"use client";
// The complaints desk: the queue, by deadline, and the answers that wait for whoever reviews their language.
import { type ReactNode, useRef, useState } from "react";
import { Screen } from "@/frame/screen";
import type { Desk } from "@/lib/desk";
import { many } from "@/lib/words";
import { Table, useAct, useAfter } from "@/parts/parts";
import { To } from "@/parts/to";
import { By, type Due, TAG, Text } from "./shared";

type Item = { number: string; customer: string; test?: boolean; subject: string; words: string; country: string; language: string; lacks: boolean; assigned?: string; mine: boolean; can_take: boolean; why_not?: string; nobody?: boolean; due: Due; state: keyof typeof TAG; state_says: string };
type ToRead = { id: number; number: string; language: string; language_name: string; by: string; text: string; original?: string; written_in?: string };
type Queue = { handles: boolean; complaints: Item[]; totals: Record<string, number>; elsewhere: number; to_read: ToRead[] };
const SHOW = [["", "Open", "all"], ["mine", "Mine", "mine"], ["free", "Without anybody", "free"], ["answered", "Answered", "answered"]], at = (c: Item) => `/complaints/${encodeURIComponent(c.number)}`;
const EMPTY: Record<string, string> = { mine: "You have no complaint", free: "Every complaint has somebody", answered: "Nothing has been answered in the last 30 days" };

export default () => <Screen name="complaints" load={async desk => {
  const given = new URLSearchParams(location.search).get("show") ?? "", show = SHOW.some(([k]) => k === given) ? given : "";
  return { show, queue: await desk.call<Queue>("complaint_list", show ? { show } : {}) };
}}>{(desk, data) => <Complaints desk={desk} {...data} />}</Screen>;

function Complaints({ desk, queue, show: first }: { desk: Desk; queue: Queue; show: string }) {
  const [got, setGot] = useState(queue), [show, setShow] = useState(first), turn = useRef(0), heading = useRef<HTMLHeadingElement>(null), act = useAct(), after = useAfter();
  async function load(show: string) { const now = ++turn.current, got = await desk.call<Queue>("complaint_list", show ? { show } : {}); if (now === turn.current && desk.alive()) { setGot(got); setShow(show); } return got; }
  const pick = (k: string, n: string) => act.run(async () => { const got = await load(k); if (!desk.alive()) return; desk.move("/complaints", { show: k }); desk.say(many(got.totals[n], "complaint")); });
  const take = (c: Item) => act.run(async () => { try { await desk.call("complaint_take", { number: c.number }); if (desk.alive()) await desk.visit(at(c)); } catch (e) { await load(show).catch(() => {}); throw e; } });
  const read = async () => { await load(show); desk.say("Noted."); after(() => heading.current?.focus()); };
  const cells = (c: Item): ReactNode[] => [<><To href={at(c)}>{c.number}</To>{c.test && <span className="tag">Test</span>}</>, c.customer,
    <div key="about"><span>{c.subject}</span><span className="note small">“{c.words.length > 140 ? `${c.words.slice(0, 140)}…` : c.words}”</span></div>, c.country, c.lacks ? <span key="language" className="strong">{c.language}</span> : c.language,
    <div key="who" className="row"><span>{c.assigned ? c.mine ? "You" : c.assigned : "Nobody"}</span>{c.can_take && <button type="button" aria-label={`Take the complaint ${c.number}`} disabled={act.busy} onClick={() => take(c)}>Take it</button>}{c.why_not && <span className="note">{c.why_not}</span>}{c.nobody && <span className="tag bad">Nobody can review this complaint</span>}</div>,
    <div key="when" className="row"><By due={c.due} /><span className={`tag ${TAG[c.state]}`}>{c.state_says}</span></div>];
  return <>
    <div className="head"><div><h1 ref={heading} tabIndex={-1}>Complaints</h1><p className="note">Whoever took part in what a customer complains of cannot review it. The late ones come first, and those whose deadline is not known.</p></div></div>
    <div className="stack wide">{got.to_read.length ? <section className="panel"><h2>Answers for you to read</h2>{got.to_read.map(r => <ToReview key={r.id} desk={desk} r={r} done={read} />)}</section>
      : !got.handles && <div className="empty"><h2>No answer waits for you</h2><p>One appears here when nobody of the team speaks its language and you review it.</p></div>}</div>
    {got.handles && <div className="tabs" role="group" aria-label="Which complaints">{SHOW.map(([k, name, n]) => <button key={k} type="button" aria-pressed={k === show} onClick={() => pick(k, n)}>{name}, {got.totals[n]}</button>)}</div>}{act.wrong}
    <div className="stack wide">{got.handles && <>{got.complaints.length ? <Table cls="attended complaints" heads={["Number", "Customer", "What it is about", "Country", "Language", "Who has it", "By when"]} rows={got.complaints.map(c => ({ key: c.number, cells: cells(c) }))} />
        : <div className="empty"><h2>{EMPTY[show] ?? "There are no open complaints"}</h2><p>A complaint appears here when a customer sends one from the chat and it is for your team.</p></div>}
      {!!got.elsewhere && <p className="note">There {got.elsewhere === 1 ? "is" : "are"} {many(got.elsewhere, "more open complaint")} of other teams or countries. You cannot see what is in {got.elsewhere === 1 ? "it" : "them"}.</p>}</>}</div></>;
}

/** An answer for whoever reviews the language. They read it and say whether it reads well: the text is not theirs to change */
function ToReview({ desk, r, done }: { desk: Desk; r: ToRead; done: () => Promise<void> }) {
  const [changing, setChanging] = useState(false), [note, setNote] = useState(""), act = useAct(), send = (given: object) => act.run(async () => { await desk.call("complaint_read", { reading: r.id, ...given }); await done(); });
  return <article className="boxed stack"><h3>The answer to {r.number}, in {r.language_name}</h3><p className="note">{r.by} asks you to read it. The customer has not received it.</p><Text lang={r.language}>{r.text}</Text>
    {r.original && <><h4>What it was translated from</h4><Text lang={r.written_in}>{r.original}</Text></>}
    <div className="row"><button type="button" className="main" disabled={act.busy} onClick={() => send({ good: true })}>It reads well</button>{!changing && <button type="button" disabled={act.busy} onClick={() => setChanging(true)}>It has to change</button>}</div>
    <div className="stack">{changing && <><label className="field">What has to change<textarea autoFocus rows={3} maxLength={4000} value={note} onChange={e => setNote(e.target.value)} /></label><div className="row"><button type="button" className="main" disabled={act.busy} onClick={() => send({ good: false, note })}>Send it back</button></div></>}</div>{act.wrong}</article>;
}
