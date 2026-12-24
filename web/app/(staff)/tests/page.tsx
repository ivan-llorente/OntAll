"use client";
// The prepared tests: what the experiments ask, and what each reply has to say. Those that are proposed as critical come first, until an owner reviews them.
import { useState } from "react";
import { Screen } from "@/frame/screen";
import type { Desk } from "@/lib/desk";
import { many } from "@/lib/words";
import { Table, useAct } from "@/parts/parts";
import { To } from "@/parts/to";
import { type Marked, Marks, SETS, STATE, type State, Trail } from "./shared";

type Test = Marked & { item: string; asked: string; market?: string; language?: string; kind: keyof typeof SETS; looks: [string, string[]][]; state: State; waits?: boolean };
type List = { tests: Test[]; write: boolean; hidden: number; reserved?: { n: number; aim: number; enough: number; topics: number }; reasons: Record<string, string>; agree: boolean };
const at = (t: Test) => `/tests/${encodeURIComponent(t.item)}`;

export default () => <Screen name="tests" load={desk => desk.call<List>("test_list")}>{(desk, data) => <Tests desk={desk} {...data} />}</Screen>;

function Tests({ desk, tests, write, hidden, reserved, reasons, agree }: List & { desk: Desk }) {
  const [find, setFind] = useState(""), wanted = find.trim().toLowerCase(), found = tests.filter(t => [t.asked, t.market, t.language, t.item, t.critical && "critical", t.reserved && "reserved"].join(" ").toLowerCase().includes(wanted)), waiting = tests.filter(t => t.critical && !t.agreed);
  return <><Trail />
    <div className="head"><div><h1>Tests</h1><p className="note">What the experiments ask, and what each reply has to say. Open one to correct how it is written.</p></div>{write && <To className="button main" href="/tests/new">Write a new question</To>}</div>
    {!!waiting.length && <Review desk={desk} waiting={waiting} reasons={reasons} agree={agree} />}
    {hidden ? <p className="note">There {hidden === 1 ? "is 1 reserved question" : `are ${hidden} reserved questions`} more, which only Quality and Risk read, so that nobody writes only to pass them.</p>
      : reserved && <p className="note">{many(reserved.n, "reserved question")}. The aim is {reserved.aim} for each topic: {reserved.enough} of {many(reserved.topics, "topic")} {reserved.enough === 1 ? "has" : "have"} them.</p>}
    <label className="field narrow">Look for a test<input type="search" value={find} onChange={e => setFind(e.target.value)} /></label><p className="note" aria-live="polite">{many(found.length, "test")}</p>
    {found.length ? <Table cls="tests" heads={["Question", "Country and language", "What it looks for", "State"]} rows={found.map(t => ({ key: t.item, cells: [<To key="asked" href={at(t)}>{t.asked}</To>, [t.market, t.language].filter(Boolean).join(", "),
        <div key="looks"><p className="note">{SETS[t.kind]}</p>{t.looks.length ? t.looks.map(([name, values], n) => <p key={n}>{name}: {values.join(", ")}</p>) : <p>Only which topic opens</p>}</div>,
        <div key="state" className="row">{t.waits && t.state !== "proposed" && <span className={STATE.proposed[1]}>{STATE.proposed[0]}</span>}<span className={STATE[t.state][1]}>{STATE[t.state][0]}</span><Marks t={t} reasons={reasons} /></div>] }))} />
      : <p className="empty">{tests.length ? "No test has those words." : "There are no tests in this company."}</p>}</>;
}

/** The critical questions that the files propose. They count when an owner has reviewed them */
function Review({ desk, waiting, reasons, agree }: { desk: Desk; waiting: Test[]; reasons: Record<string, string>; agree: boolean }) {
  const { busy, run, wrong } = useAct(), go = () => run(async () => { await desk.call("critical_agree", { ids: waiting.map(t => t.item) }); if (!desk.alive()) return; await desk.visit("/tests"); desk.say("Reviewed. A change cannot be signed if one of them gets worse."); });
  return <section className="panel boxed waits"><h2>{many(waiting.length, "critical question")} to review</h2><p>They are proposed. Until an owner reviews them they do not count as critical. Then, a change that makes one worse cannot be signed, whatever the reason.</p>
    <ul className="rows">{waiting.map(t => <li key={t.item}><To href={at(t)}>{t.asked}</To><p className="note">{[reasons[t.critical!], t.market, t.language].filter(Boolean).join(", ")}</p></li>)}</ul>
    {agree ? <>{wrong}<div className="row"><button type="button" className="main" disabled={busy} onClick={go}>I have reviewed them: they are critical</button></div><p className="note">If one is not critical, Quality or Risk can take the mark off in its page.</p></> : <p className="note">An owner of a department has to review them.</p>}</section>;
}
