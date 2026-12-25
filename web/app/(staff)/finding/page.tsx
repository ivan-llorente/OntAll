"use client";
// Whether the assistant opens the right topic, for each one from worst to best. With ?draft= it is about a draft.
// Nothing here calls the model until somebody presses a button that says how much it costs.
import { useRef, useState } from "react";
import { Screen } from "@/frame/screen";
import { askFor, type Desk, type Refused } from "@/lib/desk";
import { many } from "@/lib/words";
import { Crumbs, NoModel, Table, useAct, useAfter } from "@/parts/parts";
import { To } from "@/parts/to";
import { bodyOf, type Common, type Draft, draftOf, Fix, type Fixable, HOME, Running, Tester, useFollow, whose } from "./shared";

type Row = Fixable & { id: string; department: string; phrases: number; tested: number; errors: number; right: number; not_run: { n: number; why: string }[]; instead?: { id: string; name: string; n: number }; many: number; none: number; word?: string };
type Data = Common & { drafts: { id: number; title: string }[]; department: string; departments: { id: string; name: string; phrases: number }[]; topics: number; phrases: number; right: number; tested: number; errors: number; rows: Row[]; more: number };

export default () => <Screen name="finding" load={async desk => {
  const draft = draftOf();
  try { return { draft, problem: "", data: await desk.call<Data>("finding_table", bodyOf(draft)) }; } catch (e) {      // a draft with problems cannot be tested: another content can still be chosen
    if (!draft || (e as Refused).status !== 400) throw e;
    return { draft, problem: (e as Error).message, data: await desk.call<Data>("finding_table") };
  }
}}>{(desk, { data, ...given }) => <Finding desk={desk} first={data} {...given} />}</Screen>;

function Finding({ desk, first, draft, problem }: { desk: Desk; first: Data; draft: Draft; problem: string }) {
  const [data, setData] = useState(first), [team, setTeam] = useState(first.department), act = useAct(), buttons = useRef<HTMLDivElement>(null), after = useAfter();
  const load = async () => { const got = await desk.call<Data>("finding_table", problem ? {} : bodyOf(draft)); if (desk.alive()) setData(got); }, given = { desk, act, data, draft, load };
  useFollow(desk, data, load);
  const mine = data.departments.find(d => d.id === team)!, more = draft ? { draft } : {}, drafts = data.drafts.map(d => ({ id: String(d.id), name: `Draft: ${d.title}` }));
  if (draft && !drafts.some(d => d.id === draft)) drafts.push({ id: draft, name: `Draft ${draft}` });
  const small = (text: string, key?: number) => <div key={key} className="note small">{text}</div>;
  const line = (r: Row) => { const waiting = r.phrases - r.tested - r.errors; return [
    <><To href={`${HOME}/${encodeURIComponent(r.id)}`} more={more}>{r.name}</To>{small(r.department)}</>,
    <div key="well">{r.tested ? <b>{r.right} of {r.tested}</b> : !r.errors && <span className="tag">{r.phrases || r.not_run.length ? "Not tested" : "No phrases"}</span>}{!!r.errors && small(`No result: ${r.errors}`)}{!!waiting && !!(r.tested || r.errors) && small(`${waiting} not tested yet`)}{r.not_run.map((x, n) => small(`${many(x.n, "phrase")} not tested. ${x.why}`, n))}</div>,
    r.instead || r.many || r.none ? <div key="instead">{r.instead && <div>{r.instead.name}<span className="note">, {many(r.instead.n, "time")}</span></div>}{!!r.many && small(`Opens too many: ${many(r.many, "time")}`)}{!!r.none && small(`Opens none: ${many(r.none, "time")}`)}</div> : null,
    r.word && `“${r.word}”`, r.tested ? <Fix key="fix" desk={desk} act={act} row={r} draft={draft} /> : null]; };
  return <>
    <div><Crumbs><To href="/content">Content</To></Crumbs><div className="head"><div><h1>How is each topic found?</h1><p className="note">The system asks the same thing in many ways, in the customers' languages, and looks only at which topic the assistant opens.</p></div></div></div>
    <section className="panel boxed"><div className="pair"><label className="field">Content to test<select value={draft ?? ""} onChange={e => desk.visit(HOME, { draft: e.target.value })}><option value="">Published: what customers get</option>{drafts.map(d => <option key={d.id} value={d.id}>{d.name}</option>)}</select></label>
        <label className="field">Department<select value={team} onChange={e => { setTeam(e.target.value); after(() => desk.say(buttons.current?.firstElementChild?.textContent ?? "")); }}>{data.departments.map(d => <option key={d.id} value={d.id}>{d.name}</option>)}</select></label></div>
      {data.can && !problem && <div className="row" ref={buttons}><Tester {...given} name={mine.name} n={mine.phrases} scope={{ department: team }} cls="main" /><Tester {...given} name={data.topics === 1 ? "the only topic" : `the ${data.topics} topics`} n={data.phrases} scope={{}} /></div>}{act.wrong}
      {!data.can ? <p className="note">You can read the results. To run a test you need permission to propose changes. {askFor(desk.me)}</p> : !data.engine.ready ? <NoModel engine={data.engine} />
        : <p className="note">It calls {data.engine.model} with your key and costs money. {data.each == null ? "After the first test, this page estimates the price from it." : "The price is an estimate from the last test with this model."}{data.busy && !data.run?.running && " Another test is running now: wait until it finishes."}</p>}</section>
    {(problem || data.run) && <div className="stack">{problem && <div className="notice bad"><p>{problem}</p><To className="button" href={`/drafts/${draft}`}>Open the draft</To></div>}<Running desk={desk} run={data.run} /></div>}
    {!problem && <><div className="stack">{data.model ? <><dl className="metrics"><div className="first"><dt>phrases open the right topic</dt><dd>{data.right} of {data.tested}</dd></div><div><dt>phrases tested</dt><dd>{data.tested + data.errors} of {data.phrases}</dd></div>{!!data.errors && <div><dt>no result: the model failed</dt><dd>{data.errors}</dd></div>}</dl><p className="note">{whose(data)}</p></>
          : <div className="empty"><h2>Nothing has been tested yet</h2><p>Not tested does not mean wrong: it means that nobody knows yet. Begin with one department.</p></div>}</div>
      <div className="stack wide"><Table cls="finding" heads={["Asked about", "Opens well", "Sometimes opens", "Suspicious word", "What you can do"]} rows={data.rows.map(r => ({ key: r.id, cells: line(r) }))} />
        {!!data.more && <p className="note">And {many(data.more, "more topic")}, not tested or better than these.</p>}<p className="note">Suspicious means that this word could confuse them. It is confirmed by removing it in a draft and testing again.</p></div></>}</>;
}
