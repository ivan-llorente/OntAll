"use client";
// How each flow goes, /processes: drawn from its cards, the same that the gate reads, for each country. Below, what the cards leave without an answer: the questions for operations.
import { Screen } from "@/frame/screen";
import type { Desk } from "@/lib/desk";
import { capital, many } from "@/lib/words";
import type { List, Process } from "@/parts/flow";
import { Choices, Table } from "@/parts/parts";
import { To } from "@/parts/to";

type Data = { flows: { id: string; name: string }[]; process: Process | null };

export default () => <Screen name="processes" load={async (desk): Promise<Data> => {
  const asked = new URLSearchParams(location.search), { flows } = await desk.call<List>("flows_list"), flow = flows.find(f => f.id === asked.get("flow")) ?? flows[0];
  return { flows, process: flow ? await desk.call<Process>("flows_cards", { flow: flow.id, country: asked.get("country") ?? undefined }) : null };
}}>{(desk, { flows, process }) => process ? <Drawn desk={desk} flows={flows} p={process} /> : <><div className="head"><h1>Processes</h1></div><div className="empty"><h2>{desk.companyName} has no processes for you yet</h2><p>They are written in cards, in the folder of the company.</p><To className="button" href="/how-it-works/mechanisms/flows">How a flow is made</To></div></>}</Screen>;

const said = (when: Record<string, unknown>) => Object.entries(when).map(([k, v]) => `${k}: ${v === true ? "yes" : v === false ? "no" : v}`).join(", ");

function Drawn({ desk, flows, p }: { desk: Desk; flows: Data["flows"]; p: Process }) {
  const country = p.countries.find(c => c.id === p.country)!.name;
  return <>
    <div className="head"><div><h1>Processes</h1><p className="note">Nobody has drawn them. Each card says what a step needs and what it leaves, and the order comes out of that.</p></div></div>
    <div className="row"><Choices label="Process" all={flows.map(f => [f.id, f.name])} now={p.id} pick={id => desk.visit("/processes", { flow: id })} /></div>
    <section className="panel">
      <header><h2>{p.name}</h2>{p.countries.length > 1 && <Choices label="Country" all={p.countries.map(c => [c.id, c.name])} now={p.country} pick={id => desk.visit("/processes", { flow: p.id, country: id })} />}</header>
      <p>{p.definition}. {p.team}, {country}. It ends when {p.goal.join(", and ")}.</p>
      <ol className="steps-of">{p.steps.map((s, n) => <li key={s.id} className={s.place !== p.steps[n - 1]?.place ? "new" : undefined}>
        <span className="place">{s.place !== p.steps[n - 1]?.place ? s.place : <span className="note">or</span>}</span>
        <span className={`by by-${s.actor}`}>{capital(s.actor)}</span>
        <div className="stack tight"><h3>{s.name}</h3><p className="note">{s.effect}</p>{s.anyway && <p className="note">It is done even if the case cannot get to its end.</p>}{s.loose && <p className="notice bad">It waits for no other step and follows no rule, so it would be done at once.</p>}</div>
        <dl className="facts">
          <dt>It needs</dt><dd>{s.needs.length ? s.needs.map(n => <p key={n}>{capital(n)}</p>) : "Nothing"}</dd>
          {!!s.rules.length && <><dt>Rules</dt><dd>{s.rules.map(r => <p key={r.id}>{r.says}{r.shared && <> <span className="tag good">Also in the Assistant</span></>}</p>)}</dd></>}
          {p.customer && <><dt>Proof of identity</dt><dd>{s.proof}</dd></>}
          {s.signature !== "Never" && <><dt>Second signature</dt><dd>{s.signature}</dd></>}
        </dl></li>)}</ol>
    </section>
    <section className="panel"><h2>Questions for operations</h2>
      <p>{p.whole ? `All the situations that the rules tell apart were tried: ${p.seen.toLocaleString("en-GB")}.` : `The first ${p.seen.toLocaleString("en-GB")} situations were tried, and there are more.`} {p.questions.length ? `In ${p.stuck.toLocaleString("en-GB")} of them nobody could go on, for ${many(p.questions.length, "reason")}. What is done then? Nobody has written it.` : "In all of them somebody could go on."}</p>
      {!!p.questions.length && <Table cls="asked" heads={["What stops it", "At the step", "For example, when"]} rows={p.questions.map((q, n) => ({ key: n, cells: [q.says, q.step || "None", said(q.when)] }))} />}
    </section>
  </>;
}
