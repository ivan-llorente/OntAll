"use client";
// The front of OntAll Flows, /flows: its cases, with those that wait for this person first, and how to start one.
// In the simulation, whoever attends them also says what a customer writes and what comes on its day.
import { useState } from "react";
import { Screen } from "@/frame/screen";
import type { Desk } from "@/lib/desk";
import { when } from "@/lib/words";
import { type Flow, type List, TAG } from "@/parts/flow";
import { Area, Table, useAct, useEvery } from "@/parts/parts";
import { To } from "@/parts/to";

export default () => <Screen name="flows" load={desk => desk.call<List>("flows_list")}>{(desk, first) => first.flows.length ? <Cases desk={desk} first={first} /> : <Nothing desk={desk} />}</Screen>;

const Nothing = ({ desk }: { desk: Desk }) => <>
  <div className="head"><h1>Flow cases</h1></div>
  <div className="empty"><h2>{desk.companyName} has no flows for you yet</h2><p>A flow is written in cards, in the folder of the company: what it is about, its goal and what each step needs. The invented shop, Tienda Marejada, has three, and the invented bank, Banco Alisio, has one.</p><To className="button" href="/how-it-works/mechanisms/flows">How a flow is made</To></div>
</>;

function Cases({ desk, first }: { desk: Desk; first: List }) {
  const [got, setGot] = useState(first), [flow, setFlow] = useState<Flow | null>(null);
  useEvery(10_000, async () => { try { const now = await desk.call<List>("flows_list"); if (desk.alive()) setGot(now); } catch { /* the next time */ } });
  const mine = got.cases.filter(c => c.yours), rest = got.cases.filter(c => !c.yours);
  const rows = (all: List["cases"]) => <Table cls="attended" heads={["Case", "How it is", "Country", "Last change"]} rows={all.map(c => ({ key: c.id, cells: [
    <><To href={`/flows/${c.id}`}>{c.customer ? `${c.name}, ${c.customer}` : c.name}</To><span className="note">{c.number}</span></>, <span className={TAG[c.state]}>{c.says}</span>, c.country, when(c.changed)] }))} />;
  return <>
    <div className="head"><div><h1>Flow cases</h1><p className="note">Each case goes on by itself as far as the rules let it. It stops when it needs a person, a signature, proof of who the customer is or an answer.</p></div></div>
    <section className="panel"><h2>Start one</h2>
      <ul className="starts">{got.flows.map(f => <li key={f.id}><div><h3>{f.name}</h3><p className="note">{f.definition}. {f.team}.</p></div>
        <div className="row"><button type="button" aria-expanded={flow?.id === f.id} onClick={() => setFlow(flow?.id === f.id ? null : f)}>Start</button><To href="/processes" more={{ flow: f.id }}>See its steps</To></div>
        {flow?.id === f.id && <Start key={f.id} desk={desk} flow={f} got={got} />}</li>)}</ul>
    </section>
    <section className="panel"><h2>They wait for you</h2>{mine.length ? rows(mine) : <p className="note">None now.</p>}</section>
    <section className="panel"><h2>The rest</h2>{rest.length ? rows(rest) : <p className="note">None yet.</p>}</section>
  </>;
}

const HOW = { operator: "I start it for a customer", customer: "An email arrives", schedule: "Its day comes" };
const HELP = { operator: "You say who the customer is, and it is written down that you did. A step may still ask them for proof.", customer: "The address says who writes, and it proves nothing. The flow checks it before it does something that needs it.", schedule: "It has no customer." };

function Start({ desk, flow, got }: { desk: Desk; flow: Flow; got: List }) {
  const act = useAct(), [as, setAs] = useState(flow.starts[0].id), [customer, setCustomer] = useState(as === "schedule" ? "" : got.customers[0]?.id ?? ""), [said, setSaid] = useState<Record<string, string>>({});
  const start = flow.starts.find(s => s.id === as)!, who = got.customers.find(c => c.id === customer);
  const put = (id: string, value: string) => setSaid(s => ({ ...s, [id]: value }));
  const known = (id: string) => who?.things[id] ?? [];
  const values = Object.fromEntries(start.asks.map(a => [a.id, said[a.id] ?? (a.about ? known(a.id)[0]?.id ?? "" : "")]));
  const send = () => act.run(async () => { const { id } = await desk.call<{ id: string }>("flows_start", { flow: flow.id, as, customer: customer || null, said: values }); await desk.visit(`/flows/${id}`); });
  return <form className="boxed stack start-one" onSubmit={e => { e.preventDefault(); send(); }}>
    {flow.starts.length > 1 && <fieldset><legend>How it begins</legend>{flow.starts.map(s => <label key={s.id} className="check"><input type="radio" name="as" checked={as === s.id} onChange={() => { setAs(s.id); if (!customer && s.id === "operator") setCustomer(got.customers[0]?.id ?? ""); }} />{HOW[s.id]}</label>)}</fieldset>}
    <p className="note">{HELP[as]}</p>
    {as !== "schedule" && <label className="field">{as === "customer" ? "Whose address it comes from" : "Customer"}<select value={customer} onChange={e => { setCustomer(e.target.value); setSaid({}); }}>
      {got.customers.map(c => <option key={c.id} value={c.id}>{c.name}, {c.country}</option>)}{as === "customer" && <option value="">An address that nobody knows</option>}</select></label>}
    {!!flow.examples.length && <div className="row"><span className="note">Fill it with an example:</span>{flow.examples.map(x => <button key={x.name} type="button" className="plain" onClick={() => setSaid(Object.fromEntries(start.asks.map(a => [a.id, a.long ? x.says : a.id === "month" ? x.month ?? "" : ""])))}>{x.name}</button>)}</div>}
    {start.asks.map(a => a.about ? <label key={a.id} className="field">{a.name}<select value={values[a.id]} onChange={e => put(a.id, e.target.value)}>{known(a.id).map(o => <option key={o.id} value={o.id}>{o.id}: {o.says}</option>)}</select>{!known(a.id).length && <small>This customer has none.</small>}</label>
      : a.long ? <Area key={a.id} label={a.name} value={values[a.id]} set={v => put(a.id, v)} rows={3} required />
        : <label key={a.id} className="field">{a.name}<input value={values[a.id]} maxLength={200} required onChange={e => put(a.id, e.target.value)} /></label>)}
    {act.wrong}
    <div><button className="main" disabled={act.busy}>Start the case</button></div>
  </form>;
}
