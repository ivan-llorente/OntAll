"use client";
// The checks that help to know where a failure broke, each one changing one thing only, and how the failure ends.
import type { Named } from "@/lib/happened";
import { many, when } from "@/lib/words";
import { Fold, price } from "@/parts/parts";
import { Stop } from "../../shared";
import { type Given, type Kind, Reasoned, Tried } from "./shared";

export const CHECKS = {
  text: ["Check the saved text again", "Whether the failure is in the test. It does not call the assistant"],
  topic: ["Repeat opening the right topic", "If it passes, the problem is how the topic is chosen"],
  card: ["Repeat with this card only", "If it passes, the neighbouring cards get in the way"] };
type More = Given & { named: Named; stop: () => Promise<unknown> };

/** The last result of a check, or how it goes */
function Outcome({ d, named, stop, kind }: More & { kind: Kind }) {
  const p = d.checks[kind].last;
  if (!p) return null;
  const list = !!p.replies.length && <Fold title="Read the replies"><Tried all={p.replies} named={named} /></Fold>;
  if (p.running) return <><p>{p.replies.length} of {p.times} done</p><progress max={p.times} value={p.replies.length} aria-label="Conversations done" />{d.can && <div className="row"><Stop work={stop} stopping={p.stopping} /></div>}{list}</>;
  return <>{kind !== "text" && <p><b>{p.pass} of {p.of} pass</b>{!!p.lost && `, ${p.lost} without an answer`}{p.replies.length < p.times && `. Stopped after ${p.replies.length} of ${p.times}`}.</p>}{p.says && <p>{p.says}</p>}
    <p className="note small">{[`${p.by}, ${when(p.at)}`, p.model && `with ${p.model}`, p.release && `release ${p.release}`, p.cost && price(p.cost)].filter(Boolean).join(", ")}.</p>{list}</>;
}

/** A button that repeats the question, with what it costs, or why it cannot */
function Ask({ d, send, busy, kind, name, cls }: Given & { kind: Kind; name: string; cls?: string }) {
  const text = kind === "text", no = d.checks[kind].why_not || (text ? "" : !d.engine.ready ? `${d.engine.key || d.engine.model} is not set, so the model cannot be called.` : d.busy ? "Some tests are already running." : ""), costs = text ? "Free" : `${many(d.times, "conversation")}, ${price(d.each)}`;
  return <>{d.can ? <div className="row"><button type="button" className={cls} disabled={busy || !!no} onClick={() => send("failure_probe", { kind }, text ? "Checked." : "Asking the assistant.", "doubt")}>{name}</button><span className="note">{costs}</span></div> : <p className="note">{costs}</p>}{no && <p className="note">{no}</p>}</>;
}

export const Checks = (given: More) => <div className="stack"><p className="note">The same question, with the model that failed, {given.d.engine.model}. Each check changes one thing only.</p>
  {(["text", "topic", "card"] as const).map(kind => { const { last } = given.d.checks[kind], [name, tells] = CHECKS[kind]; return <div key={kind} className="check-one"><div className="stack tight"><h3>{name}</h3><p className="note">{tells}.</p></div>
    <div className="stack tight">{!last?.running && <Ask {...given} kind={kind} name={last ? "Do it again" : kind === "text" ? "Check it" : "Repeat"} />}<Outcome {...given} kind={kind} /></div></div>; })}</div>;

export function End(given: More) {
  const { d, send, busy } = given;
  if (d.closed) return <p className="note">It is closed. If the question fails again, another failure is opened.</p>;
  return <div className="stack"><p>{d.passed ? `It passed the first time in experiment ${d.passed}, with what customers get. Repeat it on purpose: if it passes ${d.times} of ${d.times}, the failure closes by itself.` : `It closes by itself when, in a later experiment on what customers get, it passes the first time, and ${d.times} of ${d.times} when it is repeated on purpose.`}</p>
    {!!d.passed && !d.checks.confirm.last?.running && <Ask {...given} kind="confirm" name="Confirm that it is solved" cls="main" />}<Outcome {...given} kind="confirm" />
    {d.can && <Reasoned name="Close it by hand" label="Why it is closed" cls="plain" action="Close it" busy={busy} send={why => send("failure_close", { why }, "Closed.", "end")} />}</div>;
}
