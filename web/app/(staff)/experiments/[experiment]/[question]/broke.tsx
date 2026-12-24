"use client";
// Where a failure broke, as far as code can tell: each part of the system in order, and what is changed to correct it.
import { place } from "@/lib/happened";
import { many } from "@/lib/words";
import { Table } from "@/parts/parts";
import { To } from "@/parts/to";
import { CHECKS } from "./checks";
import type { Failure, Given, Step } from "./shared";

const MARK = { ok: ["Right", "tag good"], broken: ["Broke", "tag bad"], maybe: ["Perhaps", "tag wait"], off: ["Not reached", "tag"], unknown: ["Not known", "tag"] };
const mark = (s: Step) => MARK[s.state === "broken" && !s.sure ? "maybe" : s.state];
const others = ({ of, same, layers }: NonNullable<Failure["broke"]>["again"]) => same === of ? `The other ${many(of, "time")} that it failed, it broke here too.` : `The other ${many(of, "time")} that it failed: ${layers.map(x => `${x.n} in ${x.name.toLowerCase()}`).join(", ") || "it cannot be said"}.`;

export function Broke({ d, send, busy }: Given) {
  const b = d.broke;
  if (!b) return <p className="note">There is not enough of this run to say it: the test that ran is not kept, or the run is from before this was saved. Look at what happened inside.</p>;
  const proof = b.check && b.check !== "confirm" && !d.checks[b.check].why_not && CHECKS[b.check], test = b.layer === "test" && d.test;
  return <><div className="stack tight boxed"><p className="row"><span className={b.sure ? "tag bad" : "tag wait"}>{b.sure ? "Code shows it" : "To be confirmed"}</span><b>{b.name}</b></p><p>{b.says}</p><p><b>What to change: </b>{b.fix}.</p>{b.points_to && <p><b>With other models: </b>{b.points_to}</p>}
      {(b.piece || test) && <div className="row">{b.piece && <>{d.can && !!b.change && <button type="button" className="main" disabled={busy} onClick={() => send("failure_draft", { seen: true }, "Opening the draft.")}>Change it in a draft</button>}<To className="button" href={place(b.piece)}>See “{b.piece.name}”</To></>}{test && <To className="button" href={`/tests/${encodeURIComponent(test.id)}`} more={{ experiment: d.experiment }}>See the test</To>}</div>}
      {proof && <p className="note">To be sure: “{proof[0]}”, below. {proof[1]}.</p>}</div>
    {!!b.also.length && <ul className="stack tight">{b.also.map((x, n) => <li key={n}><b>{x.sure ? "Also" : "Or"}: {x.name.toLowerCase()}. </b>{x.says}</li>)}</ul>}
    <ol className="path">{b.steps.map(s => <li key={s.name} className={s.state}><div><b>{s.name}</b><p className="note small">{s.does}</p></div><div><span className={mark(s)[1]}>{mark(s)[0]}</span><p>{s.says}</p></div></li>)}</ol>
    {!!b.again.of && <p>{others(b.again)}</p>}
    {b.points_to && <><h3>The same question with other models</h3><Table heads={["Model", "Experiment", "This question", "Where it broke"]} rows={b.models.map(m => ({ key: m.experiment, cells: [m.model, <To key="to" href={`/experiments/${m.experiment}`}>{m.experiment}</To>, <span key="how" className={m.passed ? "tag good" : "tag bad"}>{m.passed ? "Passes" : "Does not pass"}</span>, m.broke ?? (m.passed ? "" : "Not known")] }))} /></>}
    {!b.kept && <p className="note">The content that ran is no longer there, so this compares the reply with what customers get now.</p>}</>;
}
