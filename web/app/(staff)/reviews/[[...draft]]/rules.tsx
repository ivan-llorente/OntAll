"use client";
// In a review, what a rule that changes allows from now on: what it checked and would check, and what would have happened in the last days.
// Whoever signs says first of a few cases whether they should change, and then sees what the author said of them.
import { useState } from "react";
import { many, when } from "@/lib/words";
import { Fold, useAct } from "@/parts/parts";
import { at, type Case, figures, Told, WAY } from "@/parts/told";
import { To } from "@/parts/to";
import type { Rules } from "./shared";

const word = (v: boolean) => v ? "It is what was wanted" : "It should not change";

export function Allowed({ x, draft, classify }: { x: Rules; draft: number; classify: (answers: Record<number, boolean>) => Promise<void> }) {
  const [given, setGiven] = useState<Record<number, boolean>>({}), { busy, run, wrong } = useAct(), r = x.replay, cases = r?.cases ?? [], first = cases.filter(c => "mine" in c), rest = cases.filter(c => !("mine" in c)), apart = !!first.length && !!rest.length;
  const line = (c: Case) => <li key={c.n} className="stack tight"><Told c={c} />{x.waits ? <fieldset><legend>Should it change?</legend><div className="row">{([[true, "Yes, it is right"], [false, "It should not change"]] as const).map(([v, name]) => <label key={name} className="check"><input type="radio" name={`case-${c.n}`} checked={given[c.n] === v} onChange={() => setGiven({ ...given, [c.n]: v })} />{name}</label>)}</div></fieldset>
    : "wanted" in c && <div className="row">{"mine" in c && c.mine !== c.wanted && <span className="tag bad">You do not agree</span>}<span>{c.by ?? "The author"}: {c.wanted == null ? "not classified" : word(c.wanted)}.{"mine" in c && ` You: ${word(c.mine!)}.`}</span></div>}</li>;
  return <section className="panel"><h2>What the rule allows</h2><div className="row"><span className={WAY[x.way] ?? "tag"}>{x.says}</span></div>{x.phases && <p className="notice">{x.phases}</p>}
    {x.rules.map(p => <div key={`${p.kind} ${p.id}`} className="stack tight"><h3><To href={at(p.kind, p.id)} more={{ draft }}>{p.heading || p.name}</To></h3>{p.before && p.after && p.before !== p.after && <div className="versus"><div><h4>It checked</h4><p>{p.before}</p></div><div><h4>It would check</h4><p>{p.after}</p></div></div>}
      {!!p.countries.length && <Fold title={`By country (${p.countries.length})`}><ul>{p.countries.map(c => <li key={c.name}>{c.name}: {c.says}.{c.after && ` ${c.after}`}</li>)}</ul></Fold>}</div>)}
    {r ? <><h3>What would have happened in the last {r.days} days</h3><p>{figures(r)} {many(r.total, "real decision")}, tried {when(r.at)}.</p>{r.few && <p className="notice">There are few decisions: this proves little.</p>}
      {cases.length ? <>{x.waits && <p>Classify these {x.sample.length === 1 ? "case" : `${x.sample.length} cases`} before you decide. You see what the author said when you have sent yours.</p>}<ul className="rows">{(apart ? first : cases).map(line)}</ul>{apart && <Fold title={`The other ${rest.length}`}><ul className="rows">{rest.map(line)}</ul></Fold>}
        {x.waits && <><div className="row"><button type="button" className="main" disabled={busy || Object.keys(given).length < x.sample.length} onClick={() => run(() => classify(given))}>Send my answers</button></div>{wrong}</>}</> : <p>None of them changes.</p>}</>
      : <p className="note">It was not tried with past decisions.</p>}</section>;
}
