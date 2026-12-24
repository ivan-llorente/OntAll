"use client";
// One test of an experiment: what was asked, what it answered and what went wrong, beside how it was before or beside a time that it passed.
import type { ReactNode } from "react";
import { type Attempt, checked, type Reading, type Result, wrong } from "@/lib/experiment";
import { happened, type Named } from "@/lib/happened";
import { capital } from "@/lib/words";
import { Fold } from "@/parts/parts";
import { Trace } from "@/parts/trace";

const mark = (x: Attempt) => `tag ${wrong(x) ? "bad" : checked(x) ? "good" : ""}`;
export const Said = ({ x, named }: { x: Attempt; named: Named }) => <>{x.outcome !== "not_checked" && <p className="said-text">{x.reply || "(no text)"}</p>}{!!x.problems.length && <p className={wrong(x) ? "wrong" : "note"}>{happened(x, named)}</p>}</>;
export const Inside = ({ x }: { x: Attempt }) => !!x.trace.length && <Fold title="What happened inside"><Trace all={x.trace} /></Fold>;

export function One({ x, now, id, other, moved }: { x: Result; now: Reading; id: number; other?: number; moved: boolean }) {
  const { all } = now.again(x), change = now.change(x), y = now.before.get(x), passes = wrong(x) && all.find(z => z.outcome === "pass"), title = <h3 tabIndex={-1}>{x.asked}</h3>;
  const side = (name: ReactNode, z: Result) => <div><b className="small">{name}</b><Said x={z} named={now.named} /></div>;
  if (x.reserved) return <article className="result" id={`test-${x.position}`}><div className="stack"><span className={mark(x)}>{wrong(x) ? "Wrong" : checked(x) ? "Right" : "No result"}</span></div>{title}<p className="note">It is reserved, so only how it ended is shown.{!!all.length && ` ${now.tally(x)}.`}</p></article>;      // what it asks and what was said are only for Quality, Risk and whoever audits
  return <article className="result" id={`test-${x.position}`}><div className="stack"><span className={mark(x)}>{!checked(x) ? x.outcome === "error" ? "No answer" : "Not checked" : change === "fixed" || change === "broken" ? capital(change) : wrong(x) ? "Wrong" : "Right"}</span><span className="note small">{now.where(x)}</span>{wrong(x) && <span className="note small">{now.meaning(x)}</span>}</div>{title}
    <div className="stack">{y ? <div className="versus">{side(`Now, ${id}`, x)}{side(`Before, ${other}`, y)}</div> : passes ? <div className="versus">{side("The first time: it does not pass", x)}{side("Another time: it passes", passes)}</div> : <div className="stack"><Said x={x} named={now.named} /></div>}
      {moved && <p className="notice">The question or what it looks for changed since then: this is version {x.item_version}, and that was version {y!.item_version}.</p>}{x.only_topic && <p className="note">It checks only which topic opened, not what was said.</p>}
      {!!all.length && <Fold title={now.tally(x)}><ol className="attempts">{all.map(z => <li key={z.attempt}><span className={mark(z)}>{wrong(z) ? "Wrong" : checked(z) ? "Right" : "No answer"}</span><div className="stack"><Said x={z} named={now.named} /><Inside x={z} /></div></li>)}</ol></Fold>}<Inside x={x} /></div></article>;
}
