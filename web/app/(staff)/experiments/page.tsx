"use client";
// The tests with the real model: what to run, and the history of what has run.
import { useState } from "react";
import { Screen } from "@/frame/screen";
import type { Desk } from "@/lib/desk";
import type { Ran } from "@/lib/experiment";
import { NoModel, useAct, useEvery } from "@/parts/parts";
import { To } from "@/parts/to";
import { cards, dollars, type Found, good, Listing, ran, seconds, SETS, Stop, useRunner, when } from "./shared";

type Data = { found: Found; tests: Record<string, number> };
export default () => <Screen name="experiments" load={async (desk): Promise<Data> => { const [{ tests }, found] = await Promise.all([desk.info(), desk.api<Found>("tests")]); return { tests, found }; }}>{(desk, data) => <Experiments desk={desk} {...data} />}</Screen>;

function Experiments({ desk, found, tests }: Data & { desk: Desk }) {
  const { running, runs } = found, own = runs.filter(r => r.purpose !== "check"), checks = runs.filter(r => r.purpose === "check"), total = Object.values(tests).reduce((a, b) => a + b, 0);
  const [note, setNote] = useState(""), act = useAct(), runner = useRunner(desk, found), { model: m } = runner;
  const go = (text: string, n: number, body: object, cls?: string) => <button key={text} type="button" className={cls} disabled={act.busy || !!running || !runner.ready || !total} onClick={() => act.run(() => runner.begin({ note: note.trim(), ...body }))}>{text} ({n}{runner.priced(n)})</button>;
  return <>
    <div className="head"><div><h1>Experiments</h1><p className="note">Prepared questions, requests and conversations, run with the real model and checked with fixed rules: the right topic, the figure for that market, the action that should come out, and the language. They do not judge whether the text sounds natural, so read the replies.</p></div><To className="button" href="/tests">See the tests</To></div>
    {running && <Now desk={desk} id={running} />}
    <section className="panel boxed"><h2>Run the tests</h2><div className="pair">{runner.engines}{runner.content}<label className="field">What are you trying?<input maxLength={200} placeholder="For example: shorter answers" value={note} onChange={e => setNote(e.target.value)} /></label></div>
      <div>{runner.repeats}<p className="note">The same question can pass once and fail the next time. Repeating what fails tells whether it always does.</p></div>
      {!runner.ready ? <NoModel engine={found.models[0]} /> : <p className="note">They call {m.model} with your key and cost money{m.each ? `: about ${dollars(m.each * total)} for all of them, going by ${m.guess ? "what another model read and wrote and the price of this one, so it can be quite different" : "the last run with this model"}` : ". Begin with the short one: afterwards this page estimates the price of the others if it knows the model's rates"}. To compare models, run the same tests with each one. The chat goes on with its own, and your chats stay as they are.</p>}
      <div className="row">{go("Short test", Math.min(8, total), { limit: 8 }, "main")}{Object.entries(tests).map(([k, n]) => go(SETS[k], n, { only: k }))}{go("Everything", total, {})}</div>{act.wrong}</section>
    <section className="panel"><h2>History</h2>{own.length ? <History desk={desk} runs={own} /> : <p className="note">Nothing yet. Each run is kept here with its model, its cards and its version of the program.</p>}</section>
    {!!checks.length && <section className="panel"><h2>Full checks</h2><p className="note">Before a draft is signed, all the tests run with it and with what customers use. Each check has two, one for each side.</p><History desk={desk} runs={checks} /></section>}</>;
}

/** The one that is running. When it ends the page can run others, so it opens again, but not under the hands of whoever is writing */
function Now({ desk, id }: { desk: Desk; id: number }) {
  useEvery(3000, async () => { try { if (!(await desk.api("test_report", { id })).running && desk.alive() && !document.activeElement?.matches("input, select")) desk.begin(); } catch { /* it asks again */ } });
  return <div className="notice"><p>Experiment {id} is running.</p><div className="row push"><To className="button" href={`/experiments/${id}`}>See how it goes</To><Stop work={() => desk.api("test_stop")} /></div></div>;
}

const HEADS = [{ name: "No." }, { name: "When" }, { name: "What ran" }, { name: "Model", cls: "extra" }, { name: "Cards" }, { name: "Program", cls: "extra" }, { name: "As expected", cls: "num" }, { name: "Cost", cls: "num" }, { name: "Time each", cls: "num" }, { name: "Note" }];
const History = ({ desk, runs }: { desk: Desk; runs: Ran[] }) => <Listing cls="opens" heads={HEADS} rows={runs.map(r => ({ key: r.id, open: () => desk.visit(`/experiments/${r.id}`), cells: [<To key="open" className="open" href={`/experiments/${r.id}`} aria-label={`Open experiment ${r.id}`}>{r.id}</To>, when(r.started), ran(r), r.model, cards(r), r.code || "Not known",
  good(r) + (r.tried > r.done ? `, ${r.tried - r.done} without a result` : ""), r.cost !== null && dollars(r.cost), r.seconds !== null && seconds(r.seconds), r.note] }))} />;
