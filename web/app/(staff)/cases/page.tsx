"use client";
// What the chat passed to a person, and whose each case is.
import { type ReactNode, useRef, useState } from "react";
import { Screen } from "@/frame/screen";
import type { Desk } from "@/lib/desk";
import { many } from "@/lib/words";
import { Table, useAct, useAfter } from "@/parts/parts";
import { To } from "@/parts/to";
import { type Reported, Reports, TAG } from "./shared";

type Item = { id: string; number: string; customer: string; team: string; country: string; complaint?: string; words?: string; by_model: boolean; needs: string; language: string; kind: string; state: keyof typeof TAG; state_says: string; exception?: string; test?: boolean; due?: string; overdue: boolean; assigned?: string; mine: boolean };
type Moved = { id: number; says: string; case?: string };
type List = { cases: Item[]; totals: Record<string, number>; moved: Moved[]; elsewhere: number; reports: Reported[] };
const ASKED: Record<string, string> = { "Waiting for a decision": "wait", Authorised: "good", "Another amount": "wait" }, at = (id: string) => `/cases/${encodeURIComponent(id)}`;
const SHOW = [["", "My team's", "all"], ["mine", "Mine", "mine"], ["free", "Without anybody", "free"]];
const EMPTY: Record<string, string> = { mine: "You have no case", free: "Every case has somebody" };

export default () => <Screen name="cases" load={async desk => {
  const given = new URLSearchParams(location.search).get("show") ?? "", show = SHOW.some(([k]) => k === given) ? given : "";
  return { show, list: await desk.call<List>("case_list", show ? { show } : {}) };
}}>{(desk, data) => <Cases desk={desk} {...data} />}</Screen>;

function Cases({ desk, list, show: first }: { desk: Desk; list: List; show: string }) {
  const [got, setGot] = useState(list), [show, setShow] = useState(first), turn = useRef(0), tabs = useRef<HTMLDivElement>(null), act = useAct(), after = useAfter();
  async function load(show: string) { const now = ++turn.current, got = await desk.call<List>("case_list", show ? { show } : {}); if (now === turn.current && desk.alive()) { setGot(got); setShow(show); } return got; }
  const pick = (k: string, n: string) => act.run(async () => { const got = await load(k); if (!desk.alive()) return; desk.move("/cases", { show: k }); desk.say(many(got.totals[n], "case")); });
  const take = (c: Item) => act.run(async () => { try { await desk.call("case_take", { case: c.id }); if (desk.alive()) await desk.visit(at(c.id)); } catch (e) { await load(show).catch(() => {}); throw e; } });
  const seen = (m: Moved) => act.run(async () => { await desk.call("case_moved_seen", { id: m.id }); setGot(now => ({ ...now, moved: now.moved.filter(x => x !== m) })); desk.say("Noted."); after(() => tabs.current?.querySelector<HTMLElement>("[aria-pressed=true]")?.focus()); });
  const own = (c: Item) => !!c.words && !c.by_model;
  const cells = (c: Item): ReactNode[] => [
    <><To href={c.complaint ? `/complaints/${encodeURIComponent(c.complaint)}` : at(c.id)}>{c.customer}</To><span className="note">{c.number}, {c.team}, {c.country}</span></>,
    <div key="needs"><span>{own(c) ? `“${c.words}”` : c.needs}</span><span className="note small">{own(c) ? "Their words" : c.by_model ? "Summed up by the AI" : "Written by code"}</span></div>, c.language,
    <span key="state" className="row">{c.kind === "urgent" ? <span className="tag bad">Urgent</span> : c.kind === "complaint" && <span className="tag other">Complaint</span>}<span className={`tag ${TAG[c.state]}`}>{c.state_says}</span>{c.exception && <span className={`tag ${ASKED[c.exception] ?? "bad"}`}>Exception: {c.exception[0].toLowerCase()}{c.exception.slice(1)}</span>}{c.test && <span className="tag">Test</span>}</span>,
    c.due ? <span key="due" className={c.overdue ? "tag bad" : undefined}>{c.due}</span> : <span key="due" className="note">{c.state === "for_customer" ? "When they answer" : "No term set"}</span>,
    c.assigned ? c.mine ? "You" : c.assigned : c.complaint ? "Nobody" : <button key="take" type="button" disabled={act.busy} onClick={() => take(c)}>Take it</button>];
  return <>
    <div className="head"><div><h1>Cases</h1><p className="note">What the chat could not solve and has passed to a person. The urgent ones come first.</p></div></div>
    <div className="stack told">{got.moved.map(m => <div key={m.id} className="notice"><p>{m.says}</p>{m.case && <To href={at(m.case)}>Open the case</To>}<button type="button" onClick={() => seen(m)}>Got it</button></div>)}</div>
    <div className="tabs" role="group" aria-label="Which cases" ref={tabs}>{SHOW.map(([k, name, n]) => <button key={k} type="button" aria-pressed={k === show} onClick={() => pick(k, n)}>{name}, {got.totals[n]}</button>)}</div>{act.wrong}
    <div className="stack wide">{got.cases.length ? <Table cls="attended" heads={["Customer", "What they need", "Language", "State", "Answer before", "Who has it"]} rows={got.cases.map(c => ({ key: c.id, cells: cells(c) }))} />
        : <div className="empty"><h2>{EMPTY[show] ?? "There are no open cases"}</h2><p>{show === "mine" ? "Take one from “Without anybody”." : "A case appears here when the chat passes a customer to a person of your team."}</p>{!show && <To className="button" href="/bench">Open the test bench</To>}</div>}
      {!!got.elsewhere && <p className="note">There {got.elsewhere === 1 ? "is" : "are"} {many(got.elsewhere, "more open case")} of other teams or countries. You cannot see what is in {got.elsewhere === 1 ? "it" : "them"}.</p>}
      {!!got.reports.length && <section className="panel"><h2>What you have reported</h2><Reports all={got.reports} /></section>}</div></>;
}
