"use client";
// One experiment, alone or compared with another: /experiments/<n>?against=<n>.
import { useEffect, useRef, useState } from "react";
import { Screen, useRest } from "@/frame/screen";
import { type Desk, Refused } from "@/lib/desk";
import { checked, heading, type Reading, reading, type Report, type Result, some, wrong } from "@/lib/experiment";
import { Crumbs, NoModel, useAct, useAfter } from "@/parts/parts";
import { To } from "@/parts/to";
import { cards, dollars, type Found, good, Listing, ran, seconds, Stop, useRunner, when } from "../shared";
import { Broke, Cells, Doubt, Failures } from "./figures";
import { One as Reply } from "./reply";

type Data = { found: Found; report: Report; other: Report | null };
type Filter = "changed" | "wrong" | "none" | "sample" | "all";
const WAIT = 1500;

export default function Page() {
  const id = useRest()[0];
  return <Screen name="experiments" exact={false} load={async (desk): Promise<Data> => {
    if (!/^\d+$/.test(id)) throw new Refused("There is no such experiment. Go back to Experiments.", 400);
    const asked = new URLSearchParams(location.search).get("against"), [found, report] = await Promise.all([desk.api<Found>("tests"), desk.api<Report>("test_report", { id: Number(id) })]);
    if (report.company !== desk.company) { location.replace(`/experiments/${id}?${new URLSearchParams({ company: report.company })}`); return new Promise(() => {}); }      // a link to the experiment of another company
    return { found, report, other: found.runs.some(r => String(r.id) === asked && r.id !== report.id) ? await desk.api<Report>("test_report", { id: Number(asked) }) : null };
  }}>{(desk, data) => <Experiment desk={desk} {...data} />}</Screen>;
}

function Experiment({ desk, found, report: first, other }: Data & { desk: Desk }) {
  const [r, setReport] = useState(first), [picked, setPicked] = useState<Filter | null>(null), [, look] = useState(0), [sample, setSample] = useState<number[]>([]), last = useRef<number | null>(null), was = useRef(first.running), tabs = useRef<HTMLDivElement>(null), top = useAct(), below = useAct(), after = useAfter(), runner = useRunner(desk, found);
  const now = reading(r, other), { before, change, failed, none, moved } = now, n = now.first.length, bad = failed.length, title = heading(r, now), key = r.id, busy = !!found.running && (found.running !== key || r.running);
  useEffect(() => {
    if (!r.running) { if (was.current) { document.title = `${title}, ${desk.companyName}`; desk.say(`Finished. ${title}.`); } was.current = false; return; }
    let on = true, t = setTimeout(ask, WAIT);
    async function ask() { try { const got = await desk.api<Report>("test_report", { id: key }); if (on) setReport(got); } catch { if (on) t = setTimeout(ask, WAIT); } }
    return () => { on = false; clearTimeout(t); };
  }, [r]);

  /** Takes the reader to one of them */
  function read(x: Result) { last.current = x.position; setPicked(wrong(x) ? "wrong" : "all"); look(n => n + 1); after(() => { const to = document.getElementById(`test-${x.position}`)!; to.scrollIntoView(); to.querySelector("h3")!.focus({ preventScroll: true }); }); }
  const next = () => { const at = (failed.findIndex(x => x.position === last.current) + 1) % bad; read(failed[at]); desk.say(`Failure ${at + 1} of ${bad}`); };
  function save() { const a = document.createElement("a"); a.href = URL.createObjectURL(new Blob([JSON.stringify(r, null, 1)], { type: "application/json" })); a.download = `experiment-${key}.json`; a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 1000); }
  const same = r.source || r.purpose === "check" || r.chosen.waiting ? null : r.chosen.again ? { again: r.chosen.again } : { only: r.chosen.only, limit: r.chosen.limit }, rest = found.runs.filter(x => x.id !== key), left = bad + r.errors;
  const repeats = same && !!r.planned && found.models.some(m => m.model === r.model && m.ready) && found.releases.some(x => x.id === r.release);
  const go = (text: string, total: number, what: object) => <button type="button" disabled={below.busy || !runner.ready || busy} onClick={() => below.run(() => runner.begin(what, key))}>{text} ({total}{runner.priced(total)})</button>;

  const kinds = ([["changed", "Changed", now.first.filter(x => ["fixed", "broken"].includes(change(x))), before.size > 0], ["wrong", bad === 1 ? "Does not pass" : "Do not pass", failed, bad > 0], ["none", "Without a result", none, none.length > 0], ["sample", "That pass, at random", now.first.filter(x => sample.includes(x.position)), sample.length > 0], ["all", "All", now.first, true]] as [Filter, string, Result[], boolean][]).filter(([, , , shown]) => shown);
  const [filter, , shown] = kinds.find(([k]) => k === picked) ?? kinds.find(([, , all]) => all.length) ?? kinds.at(-1)!;
  const doubt = (all: Result[]) => { const left = [...all]; setSample(Array.from({ length: Math.min(10, all.length) }, () => left.splice(Math.floor(Math.random() * left.length), 1)[0].position)); setPicked("sample"); after(() => { tabs.current?.scrollIntoView(); tabs.current?.querySelector<HTMLElement>("[aria-pressed=true]")?.focus({ preventScroll: true }); }); };
  return <>
    <div><Crumbs><To href="/experiments">Experiments</To></Crumbs><div className="head"><div><h1>{title}</h1><p className="note">Experiment {key}{r.note && `: ${r.note}`}. {ran(r)}, {when(r.started)}</p><p className="note">{desk.companyName}. Cards: {cards(r).toLowerCase()}. Model {r.model}. Program: {r.code || "not known"}.</p></div>
      <div className="row">{r.running ? <Stop work={() => desk.api("test_stop")} /> : <>{!!bad && <button type="button" className="main" onClick={next}>Read the next failure</button>}
        {repeats && <button type="button" disabled={top.busy || busy} onClick={() => top.run(() => runner.begin({ ...same, release: r.release, model: r.model }, key))}>Run it again ({r.planned}{runner.priced(r.planned, r.model)})</button>}
        {!!rest.length && <label className="row compare">Compare with <select value={other?.id ?? ""} onChange={e => desk.visit(`/experiments/${key}`, { against: e.target.value })}><option value="">Nothing</option>{rest.map(x => <option key={x.id} value={x.id}>{x.id}, {when(x.started)}, {good(x)}, {x.model}</option>)}</select></label>}
        {!!n && <button type="button" onClick={save}>Download results</button>}</>}</div></div></div>
    {top.wrong}
    <div className="stack wide">{!!n && <Metrics r={r} now={now} other={other} />}<Progress r={r} n={n} bad={bad} />{other && !r.running && <Compared r={r} other={other} now={now} />}
      {!!bad && r.broke && <Broke id={key} broke={r.broke} first={now.first} />}{!!bad && <Failures r={r} now={now} times={r.repeat || found.repeat} read={read} />}{!!n && <Cells all={now.first} change={change} compared={before.size > 0} />}{!!n && !r.running && <Doubt r={r} now={now} pick={doubt} />}
      {!!n && !r.running && (same || !!left) && <section className="panel boxed"><h2>Run it again and compare</h2><div className="pair">{runner.engines}{runner.content}</div>{runner.repeats}{!runner.ready && <NoModel engine={found.models[0]} />}<div className="row">{same && go("Run the same tests", r.planned, same)}{!!left && go("Run only what did not pass", left, { again: key })}</div>{below.wrong}</section>}
      {!!n && <section className="panel"><h2>The replies</h2><div className="tabs" role="group" aria-label="Show" ref={tabs}>{kinds.map(([k, name, all]) => <button key={k} type="button" aria-pressed={k === filter} onClick={() => setPicked(k)}>{name} ({all.length})</button>)}</div>
        <div className="rows">{shown.length ? shown.map(x => <Reply key={x.position} x={x} now={now} id={key} other={other?.id} moved={moved.includes(x)} />) : <p className="note">Nothing changed between the two.</p>}</div></section>}</div></>;
}

function Metrics({ r, now: { failed, first, before, change }, other }: { r: Report; now: Reading; other: Report | null }) {
  const bad = failed.length, count = (k: string) => String(first.filter(x => change(x) === k).length), calls = r.used?.calls ? some(r.used.calls, "call to the model", "calls to the model") : "";
  const all: [string, string, string?][] = [[String(r.good), r.good === 1 ? "passes" : "pass", "first"], [String(bad), bad === 1 ? "does not pass" : "do not pass", "first"]];
  if (r.errors) all.push([String(r.errors), "no result: the provider did not answer"]);
  if (r.not_checked) all.push([String(r.not_checked), "not checked: the card is not in this release"]);
  if (before.size) all.push([count("fixed"), `fixed since ${other!.id}`], [count("broken"), `broken since ${other!.id}`], [count("same"), "with the same result"]);
  if (r.topics) all.push([`${r.topics.without.length} of ${Object.keys(r.topics.names).length}`, "topics without any question"]);
  if (r.seconds !== null) all.push([seconds(r.seconds), "each conversation, the median"]);
  if (r.cost) all.push([dollars(r.cost), calls ? `about, for ${calls}` : "about"]); else if (calls) all.push([String(r.used!.calls), "calls to the model"]);
  return <dl className="metrics">{all.map(([value, text, cls]) => <div key={text} className={cls}><dt>{text}</dt><dd>{value}</dd></div>)}</dl>;
}

/** How it goes, or where it was stopped */
function Progress({ r, n, bad }: { r: Report; n: number; bad: number }) {
  const due = bad * r.repeat, repeated = r.results.length - n, asking = n === r.planned && due > 0;
  if (!r.running) return n < r.planned ? <p className="notice">Stopped after {n} of {r.planned}.</p> : repeated < due && <p className="notice">Stopped while it repeated what does not pass, after {repeated} of {due}.</p>;
  return <><p>{asking ? `Repeating what does not pass: ${repeated} of ${due}` : n ? `${n} of ${r.planned} done` : "Starting…"}</p><progress max={asking ? due : r.planned} value={asking ? repeated : n} aria-label={asking ? "Repetitions done" : "Tests done"} /></>;
}

const exact = (n: number) => n < 0.01 ? `$${Number(n.toPrecision(2))}` : `$${n.toFixed(3)}`;      // of one conversation, where every tenth of a cent counts
function median(all: Result[]) { const x = all.flatMap(y => y.seconds ?? []).sort((a, b) => a - b), half = x.length >> 1; return !x.length ? "Not known" : seconds(x.length % 2 ? x[half] : (x[half - 1] + x[half]) / 2); }

/** What changed between the two, and both in figures: only over the tests that are in both, so that they can be compared */
function Compared({ r, other, now: { before, first, moved } }: { r: Report; other: Report; now: Reading }) {
  if (!before.size) return first.length ? <p className="note">No test is in both this one and {other.id}, so there is nothing to compare.</p> : null;
  const only = first.length + other.tried - 2 * before.size, one = moved.length === 1, both = [...before].filter(([x, y]) => checked(x) && checked(y)), sides: [Report, Result[]][] = [[other, both.map(([, y]) => y)], [r, both.map(([x]) => x)]];
  const differs = [["model", other.model, r.model], ["cards", cards(other).toLowerCase(), cards(r).toLowerCase()], ["program", other.code || "not known", r.code || "not known"]].filter(([, a, b]) => a !== b).map(([k, a, b]) => `${k}, from ${a} to ${b}`);
  const each = (x: Report) => only ? "Only with the same tests" : x.cost === null || !x.talks ? "Not known" : exact((x.cost - (x.used?.judge?.cost || 0)) / x.talks);
  return <><p>{differs.length ? `What changed since ${other.id}: ${differs.join("; ")}.` : moved.length ? "The same model, cards and program." : "The same model, cards and program, so any difference is the model answering differently."}{!!only && ` ${some(only, "test is", "tests are")} only in one of them.`} Only first attempts are compared.</p>
    {!!moved.length && <p className="notice">{some(moved.length, "question")} changed between the two, so {one ? "its results" : "their results"} may not be comparable. {one ? "It says" : "They say"} so below.</p>}
    <Listing heads={[{ name: "" }, ...sides.map(([x]) => ({ name: `${x.id}, ${x.model}`, cls: "num" }))]} rows={[["As expected", ...sides.map(([, all]) => `${all.filter(x => !wrong(x)).length} of ${all.length}`)], ["Time of each conversation, the median", ...sides.map(([, all]) => median(all))], ["Cost of each conversation, about, repetitions included", ...sides.map(([x]) => each(x))]].map(cells => ({ key: cells[0], cells }))} /></>;
}
