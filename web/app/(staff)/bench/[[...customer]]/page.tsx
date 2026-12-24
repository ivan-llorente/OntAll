"use client";
// The test bench, /bench/<customer>: whoever tests talks as a customer, and sees what happens inside. The customers are at the side.
// What a customer really gets is the page /chat.
import { type ReactNode, useEffect, useRef, useState } from "react";
import { Side } from "@/frame/frame";
import { Screen, useRest } from "@/frame/screen";
import type { Desk, Model } from "@/lib/desk";
import { capital, words } from "@/lib/words";
import { Facts, Fold, useAct, useAfter } from "@/parts/parts";
import { To } from "@/parts/to";
import { again, busy, forget, type Talk, talk } from "./talk";
import { Talking } from "./talking";

type Customer = { name: string; market: string };
type About = { customers: Record<string, Customer>; examples: Record<string, string[]>; model: Model };
const at = (customer: string) => `/bench/${encodeURIComponent(customer)}`;

export default function Page() {
  const id = useRest()[0];
  return <Screen name="bench" exact={!id} load={async desk => {
    const { customers, examples, model } = await desk.info() as About, customer = id ?? Object.keys(customers)[0], c = customers[customer] as Customer | undefined;
    if (!id && customer) desk.move(at(customer));
    return { customers, customer, c, model, ideas: examples[customer] ?? [], own: c && talk(desk, customer) };
  }} kind={d => d.c && "fill"}>{(desk, { customers, customer, c, own, ...more }) => <>
    <Side title={c ? `Customer: ${c.name}, ${c.market}` : "Customers"} open={!c}><nav className="stack" aria-label="Customers"><h2>Talk as a customer</h2>
      <ul className="list">{Object.entries(customers).map(([k, x]) => <li key={k}><To href={at(k)} aria-current={k === customer ? "page" : undefined}><span>{x.name}</span><span>{x.market}</span></To></li>)}</ul></nav></Side>
    {c && own ? <Bench desk={desk} customer={customer} c={c} own={own} {...more} /> : <><div className="head"><h1>Test bench</h1></div><div className="notice"><p>{Object.keys(customers).length ? "There is no such customer. Pick one from the list." : "This company has no customers. Bring them in with: uv run python load.py"}</p></div></>}</>}</Screen>;
}

function Bench({ desk, customer, c, model, ideas, own }: { desk: Desk; customer: string; c: Customer; model: Model; ideas: string[]; own: Talk }) {
  const [asking, setAsking] = useState(false), ask = useRef<HTMLDivElement>(null), reset = useRef<HTMLButtonElement>(null), act = useAct(), after = useAfter(), wait = () => desk.say("Wait until the assistant has answered.");
  const fresh = () => { if (own.now.busy) return wait(); again(desk.company, customer); desk.visit(at(customer)); };
  const clear = () => busy(desk.company) ? wait() : act.run(async () => { await desk.api("reset"); forget(desk.company); await desk.visit(at(customer)); desk.say("The data is back to the beginning."); });
  return <>
    <div className="head"><div><h1>Chat as {c.name}</h1><p className="note">Customer in {c.market}. {model.ready ? `${model.model} answers` : "Nobody answers yet"}</p></div>
      <div className="row"><button type="button" ref={reset} className="plain" onClick={() => { setAsking(true); after(() => ask.current?.querySelector("button")!.focus()); }}>Reset data</button><button type="button" onClick={fresh}>New conversation</button><button type="button" onClick={() => desk.visit("/tests/new", { conversation: own.id })}>Write a test with it</button><a className="button" href={desk.address(`/chat/${encodeURIComponent(customer)}`)}>See it as the customer</a></div>
      {asking && <div className="notice" ref={ask}><p>This deletes every conversation, case and customer's report of {desk.companyName}, and puts its customers' data back as it was at the beginning.</p>
        <div className="row"><button type="button" className="danger" disabled={act.busy} onClick={clear}>Delete and reset</button><button type="button" onClick={() => { setAsking(false); after(() => reset.current?.focus()); }}>Keep everything</button></div>{act.wrong}</div>}</div>
    <Talking key={own.key} own={own} model={model} ideas={ideas} hello={`You are ${c.name}, a customer from ${c.market}. Write in any language of the company, or pick an example.`}>{answers => <Fold title="What the chat can see of this customer now"><Visible desk={desk} customer={customer} answers={answers} /></Fold>}</Talking></>;
}

type Things = Record<string, Record<string, unknown>>;
/** The data of the customer that the chat can see. `answers`: it is asked for again after each one, because the actions change it */
function Visible({ desk, customer, answers }: { desk: Desk; customer: string; answers: number }) {
  const [found, setFound] = useState<Things>({}), [wrong, setWrong] = useState("");
  useEffect(() => { let on = true; desk.api<Things>("customer", { customer }).then(x => { if (on) { setFound(x); setWrong(""); } }, e => { if (on) setWrong(e.message); }); return () => { on = false; }; }, [customer, answers]);
  return <div className="stack">{wrong ? <p className="note">{wrong}</p> : Object.entries(found).flatMap(([kind, all]) => Object.entries(all).map(([k, x]) => <div key={`${kind}/${k}`} className="stack boxed"><h3>{capital(words(kind))} {k}</h3><Value of={x} /></div>))}</div>;
}
/** Any value of the program, to be read by a person */
function Value({ of: x }: { of: unknown }): ReactNode {
  if (x === null || x === undefined || x === "") return "None";
  if (typeof x === "boolean") return x ? "Yes" : "No";
  if (typeof x !== "object") return String(x);
  if (!Array.isArray(x)) return <Facts rows={Object.entries(x).map(([k, v]) => [capital(words(k)), <Value key={k} of={v} />])} />;
  return !x.length ? "None" : x.every(v => typeof v !== "object") ? x.join(", ") : <div className="stack">{x.map((v, n) => <div key={n}><Value of={v} /></div>)}</div>;
}
