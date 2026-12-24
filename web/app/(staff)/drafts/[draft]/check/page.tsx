"use client";
// The full check of a draft before it is signed: /drafts/<id>/check. All the tests, several times, with the draft and with what customers use.
// Here is what stops the signature, the reasons of whoever writes and, for Quality, the hints about the reserved questions.
import { type ReactNode, useEffect, useRef, useState } from "react";
import { Screen, useRest } from "@/frame/screen";
import type { Desk, Refused } from "@/lib/desk";
import { and, many, when } from "@/lib/words";
import { type Asked, passes, Question, Read, type Reads, type Side } from "@/parts/checked";
import { type Engine, NoModel, price, Table, useAfter, useHold, Wrong } from "@/parts/parts";
import { To } from "@/parts/to";
import { Trail } from "../../shared";

const WAIT = 1500;
type Row = Asked & { item: string; before: Side; after: Side; reads: Reads; does: "block" | "reason" | ""; hidden: boolean; reason?: { by: string; text: string }; hint?: { by: string; text: string } };
type Check = {
  title: string; heading: string; revision: number; state: string; ok: boolean; can: boolean; hints: boolean; busy: boolean; engine: Engine; authors: string[]; release?: string; against: string; reason?: string; run?: { planned: number; done: number; stopping: boolean }; problems: string[];
  plan?: { least: number; most: number; costs?: [number, number]; known: number }; questions: number; repeat: number; most: number; experiments?: (number | null)[]; figures?: Record<"better" | "same" | "unclear" | "worse" | "none" | "lost" | "asked", number>; model: string; at: string; cost?: number; rows: Row[]; reserved: { own: boolean; shown: boolean; hidden: boolean } };

export default function FullCheck() {
  const id = Number(useRest()[0]);
  return <Screen name="drafts" exact={false} load={desk => desk.call<Check>("check_get", { id })}>{(desk, first) => <Checking desk={desk} id={id} first={first} />}</Screen>;
}

function Checking({ desk, id, first }: { desk: Desk; id: number; first: Check }) {
  const [d, setData] = useState(first), [wrong, setWrong] = useState(""), [busy, setBusy] = useState(false), [typed, setTyped] = useState<Record<string, string>>({}), [copied, setCopied] = useState<Record<string, string>>({}), page = useRef<HTMLDivElement>(null), hold = useHold(page), after = useAfter();
  const on = useRef({ shown: false, was: !!first.run, timer: undefined as ReturnType<typeof setTimeout> | undefined }).current, call = <T,>(name: string, args: object = {}) => desk.call<T>(name, { id, ...args });
  const again = (ms: number) => { clearTimeout(on.timer); on.timer = setTimeout(load, ms); };
  function take(got: Check) { const back = hold(); clearTimeout(on.timer); setData(got); back(); if (on.was && !got.run) desk.say(`The check has finished. ${got.heading}.`); on.was = !!got.run; if (got.run) again(WAIT); }
  async function load() { try { const got = await call<Check>("check_get", { show: on.shown }); if (desk.alive()) take(got); } catch (e) { if (!desk.alive()) return; setWrong((e as Error).message); if (on.was) again(WAIT * 3); } }
  useEffect(() => { if (on.was) again(WAIT); return () => clearTimeout(on.timer); }, []);
  /** Something that a person presses. What went wrong is said above, because the button may be far down */
  async function send<T>(name: string, args: object, done: (got: T) => void) {
    const back = hold(); setBusy(true); setWrong("");
    try { const got = await call<T>(name, args); if (desk.alive()) done(got); } catch (e) { setWrong((e as Error).message); after(() => page.current?.previousElementSibling?.scrollIntoView({ block: "center" })); if ((e as Refused).status === 409) load(); } finally { setBusy(false); back(); }
  }
  const forget = (key: string) => setTyped(({ [key]: _, ...rest }) => rest);
  const area = (key: string, label: string, value: string, help: string) => <label className="field">{label}<textarea id={`check-${key}`} rows={2} maxLength={2000} value={typed[key] ?? value} onChange={e => setTyped({ ...typed, [key]: e.target.value })} /><small>{help}</small></label>;

  function accept(r: Row) {
    if (r.does !== "reason") return null;
    if (!d.can) return r.reason && <p>{r.reason.by} accepts it: “{r.reason.text}”</p>;
    const key = `reason-${r.item}`, was = r.reason?.text ?? "";
    return <>{area(key, "Why you accept it", was, "Whoever signs reads it.")}<div className="row"><button type="button" disabled={busy} onClick={() => send<Check>("check_reason", { item: r.item, reason: typed[key] ?? was, show: on.shown }, got => { forget(key); take(got); desk.say("Saved. Whoever signs will read it."); })}>{r.reason ? "Change the reason" : "Save the reason"}</button></div></>;
  }
  /** What Quality tells whoever writes of a reserved question, without copying it */
  function hint(r: Row) {
    if (!d.hints || !r.reserved || !r.does || r.hidden) return null;
    const who = and(d.authors) || "whoever writes", key = `hint-${r.item}`, copies = copied[r.item], text = typed[key] ?? r.hint?.text ?? "", copy = (x = "") => setCopied(({ [r.item]: _, ...rest }) => x ? { ...rest, [r.item]: x } : rest);
    const save = (sure: boolean) => send<Check & { copies?: string }>("hint_save", { item: r.item, text, ...(sure ? { sure } : {}) }, got => {
      copy(got.copies); if (!got.copies) { forget(key); take(got); return desk.say(`Sent back to ${who}.`); }
      desk.say("Your hint copies the question."); after(() => document.getElementById(`check-other-${r.item}`)?.focus());
    });
    return <>{area(key, `Your hint for ${who}`, r.hint?.text ?? "", "Describe the problem without copying the question. If it has to be shown, it stops being reserved and another has to be added.")}<div className="row"><button type="button" disabled={busy || !!copies} onClick={() => save(false)}>Send back to {who} with a hint</button></div>
      <div>{copies && <div className="notice bad"><div className="stack"><p>Your hint copies the question: “{copies}”.</p><div className="row"><button type="button" id={`check-other-${r.item}`} onClick={() => { copy(); after(() => document.getElementById(`check-${key}`)?.focus()); }}>Write it in another way</button><button type="button" disabled={busy} onClick={() => save(true)}>Send it, and stop reserving the question</button></div></div></div>}</div></>;
  }
  const stops = (title: string, note: string, rows: Row[]) => !!rows.length && <section className="panel"><h2>{title}</h2><p className="note">{note}</p><ul className="rows">{rows.map(r => <li key={r.item} className="stack tight"><Question r={r} /><p>{passes(r.before)} with what customers use, {passes(r.after)} with the draft.</p>{r.hint && <p>Hint from {r.hint.by}: “{r.hint.text}”</p>}{accept(r)}{hint(r)}</li>)}</ul></section>;

  const now = ["ok", "blocked", "reason"].includes(d.state), old = now ? "panel" : "panel old", times = (n: number) => `${n} ${n === 1 ? "time" : "times"}`, { own, shown, hidden } = d.reserved;
  return <>
    <div><Trail><To href={`/drafts/${id}`}>The draft</To></Trail><div className="head"><div><h1>{d.heading}</h1><p>{d.title}</p><p className="note">{d.release ? `Release ${d.release}, not published, against ${d.against}, which customers ${d.state === "outdated" ? "used" : "use"}` : `Against release ${d.against}, which customers use`}. {d.authors.length ? `Written by ${and(d.authors)}.` : "Written by the AI."}</p></div>
      <To className="button" href={`/drafts/${id}`}>{d.ok && d.can ? "Go on to ask for a signature" : "Back to the draft"}</To></div></div>
    <Wrong>{wrong}</Wrong>
    <div className="stack wide" ref={page}>{d.run ? <section className="panel boxed"><div className="row"><p>{d.run.done} of {many(d.run.planned, "conversation")} done.</p>{d.can && <div className="push"><button type="button" id="check-stop" disabled={busy || d.run.stopping} onClick={() => send("check_stop", {}, () => load())}>{busy || d.run.stopping ? "Stopping…" : "Stop"}</button></div>}</div><progress max={d.run.planned || 1} value={d.run.done} aria-label="Conversations done" />
        <p className="note">A question that comes out different is asked more times on both sides, so the total can grow. You can leave this page: it goes on.</p></section> : <>
      {d.reason && !["blocked", "reason", "untested"].includes(d.state) && <p className={d.state === "invalid" ? "notice bad" : "notice"}>{d.reason}</p>}
      {d.state === "not_needed" && <p>It is of low risk and it does not touch how things are found. It can be checked all the same.</p>}{d.state === "nothing" && <p>This company has no tests yet. <To href="/tests/new">Write a question</To></p>}{d.state === "unchanged" && <p>Change something in the draft, and check it here against what customers use.</p>}
      {d.state === "untested" && <p>Before a change is signed, all the tests are asked with it and with what customers use, to know that nothing gets worse anywhere.</p>}
      <Begin d={d} busy={busy} begin={() => send("check_start", { revision: d.revision }, () => { on.was = true; desk.say("Checking…"); return load(); })} />
      {d.figures && <><section className={old}><h2>{now ? "How it comes out" : "How it came out"}</h2><Figures f={d.figures} /><p className="note">{many(d.questions, "question")}, {times(d.repeat)} each version, and up to {d.most} when one comes out different. With {d.model}, {when(d.at)}{!!d.cost && `, ${price(d.cost)}`}.</p></section>
        {own && !shown && d.experiments ? <div className="notice"><p>You write this draft and you may also read the reserved questions. If you look at them, you can write for them without wanting to. It is noted that you did.</p><button type="button" id="check-show" disabled={busy} onClick={() => { on.shown = true; load().then(() => desk.say("The reserved questions are shown.")); }}>Show reserved ones</button></div>
          : shown ? <p className="notice">The reserved questions are shown, and it has been noted.</p> : hidden && <p className="note">Some questions are reserved: you see how they come out, but not what they ask, so that nobody writes only to pass them.</p>}
        {now && <>{stops("What blocks it", "Critical questions that get worse or are not clear. No reason is enough: try another wording.", d.rows.filter(r => r.does === "block"))}{stops("What needs a reason", "Try another wording, or say why you accept it. Whoever signs reads it.", d.rows.filter(r => r.does === "reason"))}</>}
        <section className={old}><h2>What changes</h2>{d.rows.length ? <Table cls="tests" heads={["Question", "Before", "After", "Result"]} rows={d.rows.map(r => ({ key: r.item, cells: [<Question key="q" r={r} />, passes(r.before), passes(r.after), <Read key="r" as={r.reads} />] }))} /> : <p>Every question comes out the same on both sides.</p>}
          {d.experiments?.every(Boolean) && <p><To href={`/experiments/${d.experiments[1]}`} more={{ against: d.experiments[0] }}>Read all the replies, side by side</To></p>}</section></>}</>}</div>
  </>;
}

/** What to do now, and what it costs */
function Begin({ d, busy, begin }: { d: Check; busy: boolean; begin: () => void }) {
  const p = d.plan;
  if (d.problems.length) return <div className="notice bad"><div className="stack"><p>It cannot be checked until this is put right:</p><ul>{d.problems.slice(0, 8).map(x => <li key={x}>{x}</li>)}</ul></div></div>;
  if (!p) return null;
  if (!d.can) return <p className="note">Only somebody who has written this draft can check it.</p>;
  return <section className="panel boxed"><p>{!p.least ? "Everything is known already." : `Between ${p.least.toLocaleString("en-GB")} and ${many(p.most, "conversation")}, ${p.costs ? `${price(p.costs[0])} to ${price(p.costs[1])}` : "price not known yet"}.`}</p>
    <p className="note">It ignores what is stopped now. It asks {many(d.questions, "question")}, {d.repeat} {d.repeat === 1 ? "time" : "times"} each version, and up to {d.most} when one comes out different.{!!p.known && ` ${many(p.known, "answer")} ${p.known === 1 ? "is" : "are"} known already.`}</p>
    <div className="row"><button type="button" id="check-go" className="main" disabled={busy || !d.engine.ready || d.busy} onClick={begin}>{d.experiments ? "Check it again" : "Check the draft"}</button></div>
    {d.engine.ready ? <p className="note">{d.busy ? "Other tests are running now: wait until they finish." : `It calls ${d.engine.model} with your key and costs money. It reaches no customer.`}</p> : <NoModel engine={d.engine} />}</section>;
}

function Figures({ f }: { f: NonNullable<Check["figures"]> }) {
  const metric = (n: ReactNode, text: string, cls?: string) => <div className={cls}><dt>{text}</dt><dd>{n}</dd></div>;
  return <dl className="metrics">{metric(f.better, f.better === 1 ? "improves" : "improve", "first")}{metric(f.same, "same", "first")}{metric(f.unclear, "not clear", "first")}{metric(f.worse, f.worse === 1 ? "gets worse" : "get worse", "first")}{!!f.none && metric(f.none, "with nothing to compare")}{!!f.lost && metric(`${f.lost} of ${f.asked}`, "answers without a result")}</dl>;
}
