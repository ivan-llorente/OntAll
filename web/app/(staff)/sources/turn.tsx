"use client";
// "Turn into pieces": how much there is to read and about how much it costs, the button, and what goes on meanwhile. The server runs one at a time, and going on does not pay twice.
import { type ReactNode, useEffect, useRef, useState } from "react";
import type { Desk } from "@/lib/desk";
import { many } from "@/lib/words";
import { type Engine, NoModel, price, Wrong } from "@/parts/parts";
import { To } from "@/parts/to";
import { review } from "./shared";

const WAIT = 1500;
const STATE = { waiting: ["Waiting", "tag"], running: ["Now", "tag wait"], done: ["Done", "tag good"], stopped: ["Stopped", "tag"], failed: ["Failed", "tag bad"] };
type Step = { state: keyof typeof STATE; topic?: string; name: string; read: number; passages: number; pieces?: number; same?: boolean; error?: string };
type Run = { run?: number; running: boolean; stopping: boolean; steps: Step[] };
type Plan = { cost?: number; nothing: boolean; passages: number; to_read: number; to_write: number; topics: number; waiting: number; busy: boolean; engine: Engine };
type Given = { source: number } | { topic: string };
export type Turned = { given: Given; plan?: Plan; run?: Run; failed?: string };

/** What the panel needs before it is painted */
export async function planOf(desk: Desk, given: Given): Promise<Turned> {
  try { return { given, plan: await desk.call<Plan>("extract_plan", given), run: await desk.call<Run>("extract_state") }; } catch (e) { return { given, failed: (e as Error).message }; }
}

/** `done`: what the page does when it finishes */
export function Turn({ desk, first: { given, plan, run: before, failed }, done }: { desk: Desk; first: Turned; done: () => Promise<unknown> }) {
  const [going, setGoing] = useState(!!before?.running), [run, setRun] = useState<Run | null>(null), [busy, setBusy] = useState(false), [error, setError] = useState(failed ?? ""), told = useRef("");
  const now = run?.steps.find(x => x.state === "running"), saying = (s: Run, now?: Step) => s.stopping ? "Stopping when the call that has begun finishes" : now?.topic ? `Writing about ${now.name}` : "Reading the passages";
  useEffect(() => {
    if (!going) return;
    let on = true, t: ReturnType<typeof setTimeout>;
    async function follow() {
      let s: Run;
      try { s = await desk.call<Run>("extract_state"); } catch (e) { if (on) { setError(`${(e as Error).message} Trying again…`); t = setTimeout(follow, WAIT * 4); } return; }
      if (!on) return;
      setError("");
      if (!s.running) { desk.say("Finished."); await done(); return; }
      const text = saying(s, s.steps.find(x => x.state === "running")); if (text !== told.current) { told.current = text; desk.say(text); }
      setRun(s); t = setTimeout(follow, WAIT);
    }
    follow();
    return () => { on = false; clearTimeout(t); };
  }, [going]);
  async function send(name: string, body: object, then: () => void) { setBusy(true); setError(""); try { await desk.call(name, body); then(); } catch (e) { setError((e as Error).message); } finally { setBusy(false); } }

  const steps = (s: Run) => <><p>{saying(s, now)}…</p>
    <ol className="rows">{s.steps.map((x, n) => <li key={n} className="row"><span className={STATE[x.state][1]}>{STATE[x.state][0]}</span><span>{x.topic ? x.name : `Reading: ${x.read} of ${many(x.passages, "passage")}`}</span>
      {x.topic && x.state === "done" && <><span className="note">{x.pieces ? many(x.pieces, "piece") : x.same ? "It already says the same" : "No pieces"}</span><To className="push" href={review(x.topic)}>Look at them</To></>}{x.error && <span className="wrong">{x.error}</span>}</li>)}</ol>
    <div className="row"><button type="button" disabled={busy || s.stopping} onClick={() => send("extract_stop", {}, () => {})}>Stop</button><span className="note">You can leave this page. What is done is kept.</span></div></>;
  function offer(p: Plan): ReactNode {
    const left = before?.run ? before.steps.filter(x => ["failed", "stopped"].includes(x.state)) : [], cost = price(p.cost), todo = [p.to_read && `${many(p.to_read, "passage")} to read`, p.to_write && `${many(p.to_write, "passage")} already read, to write ${many(p.topics, "topic")}`].filter(Boolean).join(", ");
    return <>{!p.nothing && !!left.length && <div className="notice"><p>The last time it did not finish. {left.find(x => x.error)?.error} If you start again, it goes on from there.</p></div>}
      {p.nothing ? <p>{p.passages ? "All its passages have been read, and there is nothing new to write." : "No passage of it counts today, so nothing comes out of it."}</p> : <>
        <p>{todo}. {cost[0].toUpperCase() + cost.slice(1)}{p.cost == null && p.engine.ready && ": it will be after the first time"}.</p>
        {!p.engine.ready ? <NoModel engine={p.engine} /> : p.busy ? <p className="notice">Another test is running now. Wait until it finishes.</p>
          : <div className="row"><button type="button" className="main" disabled={busy} onClick={() => send("extract_start", given, () => { desk.say("Reading the passages…"); setGoing(true); })}>Turn into pieces</button></div>}
        <p className="note">The AI ({p.engine.model}) reads them and writes a draft for each topic. Somebody has to sign it: nothing reaches customers yet.</p></>}
      {!!p.waiting && <p className="note">{many(p.waiting, "source")} cannot be used until somebody says how much {p.waiting === 1 ? "it weighs" : "they weigh"}.</p>}</>;
  }
  return <section className="panel boxed"><h2>Turn into pieces</h2><div className="stack">{going ? run ? steps(run) : <p>Reading the passages…</p> : plan && offer(plan)}</div><Wrong>{error}</Wrong></section>;
}
