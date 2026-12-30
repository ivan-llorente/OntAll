"use client";
// One case of a flow: /flows/<id>. What has happened, what it waits for now and what is left, in one line of steps. The server decides everything.
import { useParams } from "next/navigation";
import { useState } from "react";
import { Screen } from "@/frame/screen";
import type { Desk } from "@/lib/desk";
import { and, capital, moment, when, words } from "@/lib/words";
import { type Case, TAG } from "@/parts/flow";
import { Area, Crumbs, Facts, Fold, Step, useAct } from "@/parts/parts";
import { To } from "@/parts/to";

const KNOWN = { none: "Nobody has checked who they are", basic: "The team vouches for them", strong: "They have proved who they are" };
const SAYS: Record<string, string> = { "app.ask": "Question in the app", "app.send": "Notice in the app", "alerts.open": "Fraud alert opened", "customers.phone": "Telephone changed", "mail.send": "Email to the customer", "mail.ask": "Email that asks for something", "identity.send": "Code to the contact that we already had", "payments.pay": "Payment", "payments.take": "Money taken back", "cards.block": "Card blocked", "mail.team": "Message to another team", "accounts.block": "Account blocked", "accounts.unblock": "Account unblocked", "accounts.receive": "Money that arrives is let in", "accounts.move": "Money moved to a new account", "accounts.close": "Account closed", "accounts.only_holds": "Account open only for what is on hold", "crm.update": "Change in the customer's data", "ledger.record": "Written in the ledger" };

export default function One() {
  const id = useParams<{ case: string }>().case;
  return <Screen name="flows" exact={false} load={desk => desk.call<Case>("flows_get", { case: id })}>{(desk, first) => <Open desk={desk} first={first} />}</Screen>;
}

function Open({ desk, first }: { desk: Desk; first: Case }) {
  const [c, setCase] = useState(first), ended = c.state === "finished" || c.state === "closed";
  const again = async () => setCase(await desk.call<Case>("flows_get", { case: c.id }));
  const act = useAct(again);
  const send = (name: string, more: object = {}) => act.run(async () => { const now = await desk.call<Case>(`flows_${name}`, { case: c.id, ...more }); if (desk.alive()) { setCase(now); desk.say(now.says); } });
  return <>
    <div className="stack">
      <Crumbs><To href="/flows">Flow cases</To></Crumbs>
      <div className="head"><div><h1>{c.customer ? `${c.name}, ${c.customer}` : c.name}</h1><p className="note">{c.number}. {c.team}, {c.country}. {c.started}.</p></div><span className={TAG[c.state]}>{c.says}</span></div>
    </div>
    <div className="columns flow-case">
      <div className="stack wide">
        <section className="panel"><h2>The way</h2>
          <ol className="trace line-of">
            {c.done.map((s, n) => <Step key={n} by={s.actor}><span className="what">{s.says}</span> <span className="note">{s.by ? `${s.by}, ` : ""}{when(s.at)}</span></Step>)}
            {!ended && <li className="here"><Now key={`${c.state}${c.waits.action}${c.changed}`} c={c} send={send} busy={act.busy} wrong={act.wrong} /></li>}
            {c.way.slice(c.state === "person" || c.state === "signature" || c.state === "identity" || c.state === "waiting" ? 1 : 0).map((s, n) => <li key={`w${n}`} className="ahead"><span className={`by by-${s.actor}`}>{capital(s.actor)}</span><div><p>{s.name}{s.signature && (s.maybe ? ". It may need a second signature" : ". It needs a second signature")}</p></div></li>)}
          </ol>
          {!!c.way.length && <p className="note small">What is not done yet comes out of the cards, with what is known now. It is worked out again after each step.</p>}
        </section>
      </div>
      <aside className="stack wide">
        <section className="panel"><h2>What is known</h2><Facts rows={[...(c.internal ? [] : [["Customer", <>{c.customer ?? "Nobody knows yet"}<span className="note block">{KNOWN[c.verification]}</span></>] as [string, React.ReactNode]]), ...c.facts.map(f => [capital(f.name), f.says] as [string, string])]} /></section>
        <section className="panel"><h2>What the systems did</h2><p className="note small">They are simulated: nothing leaves this computer.</p>
          {c.simulated.length ? <ul className="rows">{c.simulated.map((x, n) => <li key={n}><b>{SAYS[x.operation] ?? words(x.operation)}</b><p className="note">{x.told.map(t => `${capital(words(t.name))}: ${t.says}`).join(". ").replace(/\?\. /g, "? ")}</p></li>)}</ul> : <p>Nothing yet.</p>}
        </section>
        {!ended && <Fold title="Close it by hand"><Closing send={send} busy={act.busy} /></Fold>}
      </aside>
    </div>
  </>;
}

type Send = (name: string, more?: object) => Promise<boolean>;

/** What the case waits for, with what this person can do about it */
function Now({ c, send, busy, wrong }: { c: Case; send: Send; busy: boolean; wrong: React.ReactNode }) {
  const w = c.waits, [text, setText] = useState(""), [values, setValues] = useState<Record<string, string>>({}), [customer, setCustomer] = useState(c.customers[0]?.id ?? "");
  const others = w.who?.length ? `${and(w.who)} may do it. In this simulation, pick who you are in the header.` : "";
  return <div className="boxed stack now-waits">
    {c.state === "person" && <>
      <h3>{w.name}</h3><p>{w.effect}.</p>
      {!!w.rules?.length && <ul>{w.rules.map(r => <li key={r}>{r}.</li>)}</ul>}
      {w.why_not ? <p className="notice"><span>{w.why_not} {others}</span></p>
        : <div className="row">{w.choices?.length ? w.choices.map(x => <button key={x} type="button" disabled={busy} onClick={() => send("do", { action: w.action, choice: x })}>{capital(x)}</button>) : <button type="button" className="main" disabled={busy} onClick={() => send("do", { action: w.action })}>Do this step</button>}</div>}
    </>}
    {c.state === "signature" && <>
      <h3>{w.name}: it needs a second signature</h3><p>{w.by} asks for it. {w.effect}.</p>
      {w.why_not ? <p className="notice"><span>{w.why_not} {w.who?.length ? `${and(w.who)} may sign. In this simulation, pick who you are in the header.` : ""}</span></p>
        : <div className="row"><button type="button" className="main" disabled={busy} onClick={() => send("sign", { yes: true })}>Sign it</button><button type="button" disabled={busy} onClick={() => send("sign", { yes: false })}>Do not sign</button></div>}
    </>}
    {c.state === "identity" && <form className="stack" onSubmit={e => { e.preventDefault(); send("prove", { code: text }); }}>
      <h3>Is it really {c.customer}?</h3><p>The next step needs proof. A code went to the contact that we already had, never to one that came in the message. {w.left} tries are left.</p>
      <div className="row gap"><label className="field">The code that the customer says<input inputMode="numeric" autoComplete="off" value={text} maxLength={12} required onChange={e => setText(e.target.value)} /><small>In this simulation it is in What the systems did.</small></label><button className="main" disabled={busy}>Check the code</button></div>
    </form>}
    {c.state === "waiting" && <>
      <h3>It waits for an answer</h3><p>{w.name}. If nobody answers by {w.until && moment(w.until)}, it goes on without it.</p>
      <div className="row"><span className="note">Simulate it:</span>{w.choices?.length ? w.choices.map(x => <button key={x} type="button" disabled={busy} onClick={() => send("answered", { yes: true, says: x })}>They answer: {x}</button>) : <button type="button" disabled={busy} onClick={() => send("answered", { yes: true })}>They answer</button>}<button type="button" disabled={busy} onClick={() => send("answered", { yes: false })}>The days pass</button></div>
    </>}
    {c.state === "stuck" && <>
      <h3>{{ rules: "No rule lets anybody go on", who: "Nobody knows who the customer is", read: "Something is not in the text", identity: "The code was wrong too many times", system: "A system did not answer" }[w.why ?? "rules"]}</h3>
      {w.says.map((x, n) => <p key={n}>{x.action && <b>{x.action}: </b>}{x.says}</p>)}
      {w.why === "rules" && !w.says.length && <p>No card says what is done in this situation. It is a question for operations.</p>}
      {w.why === "who" && <form className="row gap" onSubmit={e => { e.preventDefault(); send("identify", { customer }); }}><label className="field">Whose message it is<select value={customer} onChange={e => setCustomer(e.target.value)}>{c.customers.map(x => <option key={x.id} value={x.id}>{x.name}</option>)}</select><small>They still have to prove it.</small></label><button className="main" disabled={busy}>It is them</button></form>}
      {w.why === "read" && <form className="stack" onSubmit={e => { e.preventDefault(); send("fill", { values }); }}>{w.fields.map(f => <label key={f.id} className="field">{capital(f.says)}<input required value={values[f.id] ?? ""} maxLength={200} onChange={e => setValues({ ...values, [f.id]: e.target.value })} /></label>)}<div><button className="main" disabled={busy}>Go on with this</button></div></form>}
      {(w.why === "rules" || w.why === "system") && <div className="row"><button type="button" disabled={busy} onClick={() => send("again")}>Try once more</button><span className="note">Or close it by hand, with what was done.</span></div>}
      {w.why === "identity" && <p className="note">Speak with the customer another way, and close it by hand.</p>}
    </>}
    {wrong}
  </div>;
}

function Closing({ send, busy }: { send: Send; busy: boolean }) {
  const [why, setWhy] = useState("");
  return <form className="stack" onSubmit={e => { e.preventDefault(); send("close", { why }); }}><Area label="How it ended" value={why} set={setWhy} max={500} required /><div><button disabled={busy}>Close the case</button></div></form>;
}
