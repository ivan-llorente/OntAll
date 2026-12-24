"use client";
// What an experiment says before reading its replies: where each failure broke, what does not pass, one cell for each test, and why to doubt what passes.
import { Fragment, type ReactNode } from "react";
import { type Change, checked, type Layer, type Reading, type Report, type Result, type Seen, some, wrong } from "@/lib/experiment";
import { happened } from "@/lib/happened";
import { Facts, Fold, Table } from "@/parts/parts";
import { To } from "@/parts/to";
import { Listing, SETS } from "../shared";

const LAYER: Record<string, string> = { signals: "Noticing signals", escalation: "Passing to a person", country: "What the country has", links: "The ontology", topic: "Choosing the topic", content: "The content", answer: "Writing the answer", action: "Choosing the action", policy: "The rules of the action", language: "The language", test: "The test" };      // as in diagnosis.py
const CAUSE: Record<string, string> = { missing: "The answer is missing", topic: "Another topic opened", card: "The card is not clear", country: "The country is not theirs", links: "The ontology", rule: "A policy or a rule", assistant: "The assistant", unknown: "Not known yet" };

/** In which part of the system each failure broke, as code sees it, and the same tests with other models */
export function Broke({ id, broke: { layers, models, every, unknown, kept }, first }: { id: number; broke: NonNullable<Report["broke"]>; first: Result[] }) {
  const asks = new Map(first.map(x => [x.item, x.asked])), one = (item: string) => <To href={`/experiments/${id}/${encodeURIComponent(item)}`}>{asks.get(item)}</To>, list = (items: string[]) => <ul className="links">{items.map(x => <li key={x}>{one(x)}</li>)}</ul>;
  const questions = ({ items }: Layer) => items.length > 3 ? <div>{list(items.slice(0, 3))}<Fold title={`${items.length - 3} more`}>{list(items.slice(3))}</Fold></div> : list(items);
  return <section className="panel"><h2>Where it broke</h2><p className="note">Code follows each reply through the parts of the system, and says the first one that was not right. Open a question to see what shows it.</p>
    <Table cls="broke" heads={["Part", "Failures", "What to change", "Questions"]} rows={layers.map(x => ({ key: x.id, cells: [<><span>{x.name}</span><p className="note small">{x.does}</p></>, x.items.length, `${x.fix}.`, questions(x)] }))} />
    {!!unknown && <p className="note">{some(unknown, "failure")} cannot be placed: {unknown === 1 ? "its test is" : "their tests are"} not kept, or not shown to you.</p>}
    {!!models.length && <><h3>The same tests with other models</h3><p className="note">With the same content, in the last experiment of each model.</p>
      <Table heads={["Model", "Do not pass", "Where they broke"]} rows={models.map(m => ({ key: m.experiment, cells: [<><span>{m.model}</span><p className="note small"><To href={`/experiments/${m.experiment}`}>Experiment {m.experiment}</To></p></>, `${m.failed} of ${m.tried}`, Object.entries(m.layers).map(([k, n]) => `${LAYER[k]}: ${n}`).join(", ") || "Nowhere"] }))} />
      <p>{every.length ? <>{some(every.length, "question fails", "questions fail")} with every model. Look there at the content, the rules or the test before the model: {every.map((x, n) => <Fragment key={x}>{!!n && ", "}{one(x)}</Fragment>)}.</> : "No question fails with every model, so what is left points to each model."}</p></>}
    {!kept && <p className="note">The content that ran is no longer there, so this compares the replies with what customers get now.</p>}</section>;
}

/** What does not pass, with the cause and who has it as somebody said them in the page of the failure */
export function Failures({ r, now: { failed, again, meaning, where, named }, times, read }: { r: Report; now: Reading; times: number; read: (x: Result) => void }) {
  return <section className="panel"><h2>What does not pass</h2><Listing cls="opens failures" heads={["Question", "What happened", "When repeated", "Cause", "Who has it"].map(name => ({ name }))} rows={failed.map(x => { const { pass, of, lost } = again(x); return { key: x.position, open: () => read(x), cells: [
      <div key="asked"><button type="button" className="ask" onClick={() => read(x)}>{x.asked}</button><p className="note small">{where(x)}</p></div>, happened(x, named), <div key="again"><b>{of ? `${pass} of ${of}` : "Not repeated"}</b>{!!of && <p className="note small">{meaning(x)}{!!lost && `. ${lost} without an answer`}</p>}</div>, ...looked(r, x)] }; })} />
    <Fold title="What “when repeated” means"><Facts rows={[[`0 of ${times}`, "It always fails. Start here."], [`1 to ${times - 1}`, "Sometimes it passes. Compare two of its answers."], [`${times} of ${times}`, "It did not happen again. It is not solved."]]} /><p className="note">Repeating until it passes fixes nothing, so the whole count is always shown.</p></Fold></section>;
}

function looked(r: Report, x: Result): [ReactNode, ReactNode] {
  const none = (text: string) => <span className="note">{text}</span>, f: Seen | undefined = r.failures?.[x.item!], seen = r.broke?.tests[x.item!], closed = f && ["solved", "accepted"].includes(f.state);
  if (!x.item || r.running) return [none("Not looked at"), none("Not looked at")];
  const said = !f || f.state === "new" || f.state === "watching" ? seen ? <div><span>{seen.name}</span><p className="note small">Seen by code</p></div> : none("Not looked at") : f.state === "solved" ? "Solved" : f.state === "accepted" ? "Closed by hand" : f.correct === "yes" ? "The test" : f.cause ? CAUSE[f.cause] : f.correct === "unknown" ? "Nobody knows yet if the reply is correct" : none("Not said yet");
  return [<div key="cause">{said}<To className="go" href={`/experiments/${r.id}/${encodeURIComponent(x.item)}`} aria-label={`Find where it broke: ${x.asked}`}>Find where it broke</To></div>, f && ["looking", "assigned"].includes(f.state) ? f.who || "Quality" : none(closed ? "Nobody: it is closed" : "Not looked at")];
}

/** One cell for each test, in the order in which they ran */
export function Cells({ all, change, compared }: { all: Result[]; change: (x: Result) => Change; compared: boolean }) {
  const cell = (x: Result) => { const c = change(x); return !checked(x) ? "none" : c === "fixed" || c === "broken" ? c : wrong(x) ? "wrong" : undefined; }, marks: [string | undefined, string][] = compared ? [[undefined, "Right in both"], ["fixed", "Fixed"], ["broken", "Broken"], ["wrong", "Wrong in both"]] : [[undefined, "Right"], ["wrong", "Wrong"]];
  if (!all.every(checked)) marks.push(["none", "Without a result"]);
  return <div className="stack boxed"><div className="cells">{[...new Set(all.map(x => x.kind))].map(kind => { const mine = all.filter(x => x.kind === kind), known = mine.filter(checked); return <Fragment key={kind}><span>{SETS[kind] || kind}</span>
      <div role="img" aria-label={`${known.filter(x => !wrong(x)).length} of ${known.length} pass`}>{mine.map(x => <i key={x.position} className={cell(x)} title={x.asked} />)}</div></Fragment>; })}</div>
    <div className="key">{marks.map(([cls, text]) => <span key={text}><i className={cls} />{text}</span>)}</div></div>;
}

export function Doubt({ r, now: { first, named }, pick }: { r: Report; now: Reading; pick: (all: Result[]) => void }) {
  const passed = first.filter(x => x.outcome === "pass"), topic = first.filter(x => x.only_topic).length, without = r.topics?.without ?? [];
  return <div className="pair">{!!passed.length && <section className="panel"><h2>Doubt what passes too</h2><p>{topic ? `${some(topic, "question checks", "questions check")} only which topic opened, not what was said.` : "The checks look for a few words and figures. They do not judge the rest of the reply."}</p>
      <div><button type="button" onClick={() => pick(passed)}>{passed.length > 10 ? "Read 10 that pass" : passed.length === 1 ? "Read the one that passes" : `Read the ${passed.length} that pass`}</button></div></section>}
    {!!without.length && <section className="panel"><h2>Not tested does not mean wrong</h2><p>No question asks about {without.length} of the {Object.keys(r.topics!.names).length} topics, so nothing here says how they are answered.</p>
      <Fold title={`See the ${some(without.length, "topic")} without questions`}><ul className="links">{without.map(t => <li key={t}><To href={`/content/topic/${encodeURIComponent(t)}`}>{named.topic(t)}</To> <To className="small" href="/tests/new" more={{ topic: t }} aria-label={`Write a question about ${named.topic(t)}`}>Write a question</To></li>)}</ul></Fold></section>}</div>;
}
