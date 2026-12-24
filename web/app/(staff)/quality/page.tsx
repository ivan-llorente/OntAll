"use client";
// What to fix today: what is seen in the conversations of the last days, what was solved without a person, whether it is well said, and how long signing takes.
// The server has already hidden the customers' data. No row says why something happens: it says what is seen.
import { type ReactNode, useEffect, useRef, useState } from "react";
import { Screen } from "@/frame/screen";
import type { Desk, More } from "@/lib/desk";
import { many, when } from "@/lib/words";
import { Table, useAct, useAfter } from "@/parts/parts";
import { To } from "@/parts/to";
import { Below, type Rest, rest } from "./below";
import { called, Drafting, type Group, Marks } from "./shared";

type State = Group["state"];
export type List = { groups: Group[]; total: number; size: number; states: Record<State, string>; totals: Record<State, number>; working?: "working" | "failed"; at?: string; owner: boolean; quality: boolean; language: boolean; invented: boolean };
type Asked = { state: State; invented: boolean; page: number };
const WAIT = 1500, NONE = { open: "Nothing to fix has been seen in the last 7 days.", fixing: "Nothing is being fixed now.", not_problem: "Nobody has set anything aside." };

export default () => <Screen name="quality" load={async desk => {
  const given = new URLSearchParams(location.search), state = given.get("state") as State, asked: Asked = { state: state in NONE ? state : "open", invented: given.get("invented") === "1", page: 0 };
  const list = await desk.call<List>("quality_list", asked);
  return { asked, list, below: await rest(desk, list, asked.invented) };
}}>{(desk, data) => <Quality desk={desk} {...data} />}</Screen>;

function Quality({ desk, ...first }: { desk: Desk; asked: Asked; list: List; below: Rest }) {
  const [asked, setAsked] = useState(first.asked), [data, setData] = useState(first.list), [below, setBelow] = useState(first.below), [ticked, setTicked] = useState(first.asked.invented), now = useRef(asked), turn = useRef(0), rows = useRef<HTMLDivElement>(null), act = useAct(), after = useAfter();
  async function load() {
    const mine = ++turn.current, { state, invented } = now.current, got = await desk.call<List>("quality_list", now.current);
    if (mine !== turn.current || !desk.alive()) return;
    desk.move("/quality", { state: state === "open" ? "" : state, invented: invented ? "1" : "" }); setAsked(now.current); setData(got); return got;
  }
  /** Asks for something else. `more`: also for what is below, that changes with it */
  const again = (next: Partial<Asked>, more = false, work?: () => Promise<unknown>) => act.run(async () => {
    now.current = { ...now.current, ...next }; await work?.(); const got = await load(); if (!got) return;
    desk.say(many(got.total, "row")); if (more) setBelow(await rest(desk, got, now.current.invented));
  });
  useEffect(() => {      // while the server counts, the page asks how it goes
    if (data.working !== "working") return;
    const t = setTimeout(() => act.run(async () => { const got = await load(); if (got && got.working !== "working") setBelow(await rest(desk, got, now.current.invented)); }), WAIT);
    return () => clearTimeout(t);
  }, [data]);
  const { state, invented, page } = asked, pages = Math.ceil(data.total / data.size), groups = data.quality || data.owner;
  const go = (text: string, page: number) => <button type="button" onClick={() => again({ page }).then(() => after(() => rows.current?.querySelector("a")?.focus()))}>{text}</button>;
  return <>
    <div className="head"><div><h1>What to fix today</h1><p className="note">{groups ? "Last 7 days, ordered by customers affected. Customers are counted, not messages, and tests do not count." : "Replies of the chat, to say whether they are well said in your language."}</p></div>
      <div className="row"><span className="note">{data.working === "working" ? "Being counted…" : data.working === "failed" ? "It could not be counted. The details are in the window where the server runs." : data.at && `Counted ${when(data.at)}. Every hour, if something has happened.`}</span>
        {groups && <button type="button" disabled={data.working === "working"} onClick={() => again({}, false, () => desk.call("quality_again", { invented }))}>Look again now</button>}
        {(data.invented || invented) && <label className="check"><input type="checkbox" checked={ticked} onChange={async e => { const on = e.target.checked; setTicked(on); if (!await again({ invented: on, page: 0 }, true)) setTicked(!on); }} />Show the invented ones</label>}</div></div>
    {invented && <p className="notice">These conversations are invented, by measure.py. None of these figures has a real customer in it.</p>}{act.wrong}
    {groups && <section className="stack"><div className="tabs">{(Object.keys(data.states) as State[]).map(k => <button key={k} type="button" aria-pressed={k === state} onClick={() => again({ state: k, page: 0 })}>{data.states[k]} ({data.totals[k]})</button>)}</div>
      <div className="stack" ref={rows}>{data.groups.length ? <><Table cls="signals" heads={["What happens", "Where", "What is known", "Next step"]} rows={data.groups.map(r => ({ key: r.id, cells: [
          <><To className="open" href={`/quality/${r.id}`}>{called(r)}</To><span className="note">{r.says}{r.kind !== "no_answer" && r.phrase && `. A customer: “${r.phrase}”`}</span><Marks r={{ ...r, invented: false }} /></>,
          <div key="where"><span>{r.country}</span><span className="note">{r.languages.join(", ")}</span></div>,
          <div key="known"><span>{r.known}</span>{r.assigned && <span className="note">{r.mine ? "You have" : `${r.assigned} has`} it</span>}{r.reason && <span className="note">{r.by}: “{r.reason}”</span>}</div>,
          <div key="next" className="row"><Next desk={desk} r={r} act={act} /></div>] }))} />
          <div className="row">{!!page && go("The ones before", page - 1)}{pages > 1 && <span className="note">Page {page + 1} of {pages}</span>}{page + 1 < pages && go("The next ones", page + 1)}</div></>
        : <div className="empty"><p>{!data.at ? "The conversations are being counted for the first time." : NONE[state]}</p></div>}</div></section>}
    <Below desk={desk} {...below} /></>;
}

/** What can be done with a group, from the list */
function Next({ desk, r, act }: { desk: Desk; r: Group; act: ReturnType<typeof useAct> }): ReactNode {
  const go = (text: string, path = `/quality/${r.id}`, more?: More) => <To className="button" href={path} more={more}>{text}</To>, draft = !!r.piece && <Drafting desk={desk} r={r} act={act} />;
  if (r.draft) return go("See the draft", `/drafts/${r.draft}`);
  switch (r.kind) {
    case "unused": return <>{go("See the topic", `/content/topic/${encodeURIComponent(r.about!.id)}`)}{draft}</>;
    case "no_answer": return r.proposes ? go("Propose an article", `/quality/${r.id}`, { do: "propose" }) : go("See examples");
    case "unfair": return go(r.conversations === 1 ? "Read the case" : `Read the ${r.conversations} cases`);
    case "promise": return go("See the trace");
    case "again": return go("See examples");
    case "fault": return draft || go("See examples");
    case "confused": return go("See how it is found", `/finding/${encodeURIComponent(r.about!.id)}`);
  }
}
