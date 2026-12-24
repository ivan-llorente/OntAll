"use client";
// One complaint, /complaints/<number>: what the customer says, what happened, what applied that day, the decision and the answer.
// A complaint is also a case, so the conversation, the reply and what can be done are those of Cases. The server decides everything; this only shows it.
import { useRef, useState } from "react";
import { Screen, useRest } from "@/frame/screen";
import type { Desk, Refused } from "@/lib/desk";
import { or, when } from "@/lib/words";
import { Crumbs, Facts, Fold, price, useAct, useAfter, useEvery } from "@/parts/parts";
import { To } from "@/parts/to";
import { Doing } from "../../cases/doing";
import { Conversation } from "../../cases/reply";
import { type Ask, decided, EVERY, fresh, Secret, Tries, type Update, useLit } from "../../cases/shared";
import { By, type Complaint, type Seen, TAG, Text } from "../shared";
import { Confirm } from "./confirm";
import { Decision, Ending, Notes, Readings } from "./own";

export default function Page() {
  const number = useRest()[0];
  return <Screen name="complaints" exact={false} load={desk => desk.call<Complaint>("complaint_get", { number })}>{(desk, data) => <One desk={desk} number={number} first={data} />}</Screen>;
}

type Confirming = { seen: Seen; given: object; done: (sent: Complaint | null) => void };
function One({ desk, number, first }: { desk: Desk; number: string; first: Complaint }) {
  const [data, setData] = useState(first), [turn, setTurn] = useState(0), [sending, setSending] = useState<"answer" | "ask">("answer"), [confirming, setConfirming] = useState<Confirming | null>(null), [told, setTold] = useState("");
  const now = useRef(first), heading = useRef<HTMLHeadingElement>(null), act = useAct(), after = useAfter(), { box, lit, light } = useLit(), c = data.case, id = c.id;
  const take = (got: Complaint) => { now.current = got; setData(got); }, reload = () => desk.call<Complaint>("complaint_get", { number, before: now.current.case.read });
  /** Asks the server for something, with what the page had read. If somebody has changed it meanwhile, it is shown as it is now */
  async function send<T>(name: string, given: object): Promise<T> {
    try { return await desk.call<T>(name, { before: now.current.case.read, ...given }); } catch (e) {
      const { status, now: more } = e as Refused & { now?: { may_ask?: boolean } };
      if (status === 409 && !more?.may_ask && desk.alive()) try { take(await reload()); } catch { /* the first reason is the one that matters */ }
      throw e;
    }
  }
  const ask: Ask = (name, given = {}) => send(name, { number, ...given });
  /** What the pieces of Cases ask, of its case. What comes back is only the case, so the whole complaint is read again */
  const askCase: Ask = async (name, given = {}) => { const got = await send<any>(name, { case: id, ...given }); return got.checked ? reload() : got; };
  const update: Update = (got, said) => { if (!desk.alive()) return; take(got); setTurn(n => n + 1); if (said) desk.say(said); };
  useEvery(EVERY, async () => {      // whether the customer has answered or somebody has read the answer. Nobody loses what they were writing
    if (!desk.alive() || !now.current.case.mine || confirming) return;
    try {
      const got = await reload(), had = now.current; if (!desk.alive()) return;
      const { messages, ...rest } = fresh(got.case), writing = box.current?.querySelector(".doing :is(input,textarea)"), next = { ...had, state: got.state, state_says: got.state_says, due: got.due, readings: got.readings, case: { ...had.case, messages, ...(writing ? {} : rest) } }; take(next);
      if (got.state !== had.state || JSON.stringify(got.readings) !== JSON.stringify(had.readings)) desk.say(`${got.state_says}.`);
      if (decided(next.case) !== decided(had.case)) desk.say("There is something new about what you asked for."); if (messages.at(-1)?.id !== had.case.messages.at(-1)?.id) desk.say("There is something new in the conversation.");
    } catch { /* the next time */ }
  });
  /** An answer is seen whole before it is sent */
  const reply = async (given: object) => {
    if (sending === "ask") return askCase("case_send", given);
    const seen = await ask<Seen>("complaint_see", given); return new Promise<Complaint | null>(done => setConfirming({ seen, given, done }));
  };
  async function confirmed({ seen, given }: Confirming) {
    const got = await ask<Complaint>(seen.can_send ? "complaint_answer" : "complaint_ask_reading", { ...given, next: seen.next }); if (seen.can_send) return got;
    update(got); setTold("It is asked for. What you have written stays here."); return null;
  }
  const part = { data, ask, update };
  return <>
    <div className="stack"><Crumbs><To href="/complaints">Complaints</To></Crumbs>
      <div className="head"><div><h1 ref={heading} tabIndex={-1}>{data.title}, {data.number}</h1><p className="note">{data.subject === "Not known yet" ? "It is not known yet what it is about" : data.subject}. {c.assigned ? c.mine ? "You have it" : `${c.assigned} has it` : "Nobody has it"}.</p>
          <div className="row"><span className="label">{data.country}</span><span className="label">{data.speaks}</span><span className={`tag ${TAG[data.state]}`}>{data.state_says}</span><By due={data.due} /></div></div>
        {c.can_take && !data.answer && <button type="button" className="main" disabled={act.busy} onClick={() => act.run(async () => { update(await ask("complaint_take"), "The complaint is yours."); after(() => heading.current?.focus()); })}>Take it</button>}</div>{act.wrong}
      {!!c.secret.length && <div className="notice bad">{c.secret.map(x => <p key={x}><b>{x}</b></p>)}</div>}{c.stop && !data.answer && <div className="notice"><p>{c.stop}</p></div>}</div>
    <p className="note" role="status">{told}</p>
    <div className="attending"><Known {...part} />
      <Conversation desk={desk} id={id} data={data.answer && c.acts ? { ...c, acts: false, stop: "The answer is sent." } : c} ask={askCase} update={update} light={light} own={{ title: "Write to the customer", name: sending === "ask" ? `Send in ${c.language.name}` : "Send the answer", send: reply, before: <>
        <fieldset><legend>What you send</legend>{([["answer", "The answer to the complaint"], ["ask", "Something that you need from the customer"]] as const).map(([k, name]) => <label key={k} className="check"><input type="radio" name="sending" value={k} checked={k === sending} onChange={() => setSending(k)} />{name}</label>)}</fieldset>
        <div className="stack tight">{sending === "ask" ? <p className="note">They answer in the chat.{!data.due.unknown && " The deadline goes on meanwhile, unless the rules of the country say that it stops."}</p> : data.missing ? <div className="notice bad"><p>{data.missing}</p></div>
          : <><p className="note">Code adds this at the end, and it cannot be taken out:</p><p className="quote small">{data.next}</p>{!!data.readers.length && <p className="note">Nobody of the team speaks the language, so {or(data.readers)} reads it first.</p>}</>}</div></> }} />
      <div className="stack wide" ref={box}><div className="stack wide">{data.state === "answered" && c.acts && <Ending {...part} />}{!data.apart && <><Decision {...part} /><Notes {...part} /><Readings all={data.readings} /></>}</div>
        <div className="stack wide"><Doing desk={desk} data={c} ask={askCase} update={update} lit={lit} turn={turn} reload={reload} /></div></div></div>
    {confirming && <Confirm number={data.number} seen={confirming.seen} send={() => confirmed(confirming)} close={sent => { confirming.done(sent); setConfirming(null); }} />}</>;
}

/** What the customer says, what happened and their data now */
function Known({ data, ask, update }: { data: Complaint; ask: Ask; update: Update }) {
  const c = data.case, act = useAct(), { answer } = data;
  return <div className="stack wide">
    <section className="panel"><h2>What the customer says</h2><p className="note">{when(data.at)}. Their words, as they wrote them.</p><Text cls="quote" lang={data.language}>{data.text}</Text>
      {data.translation ? <div className="translated"><small>Automatic translation</small><Text>{data.translation.text}</Text></div>
        : data.language !== c.language.mine && c.acts && c.help.engine.ready && <><button type="button" disabled={act.busy} onClick={() => act.run(async () => update(await ask("complaint_translate"), "It is translated."))}>Translate it into {c.language.mine_name} ({price(data.price)})</button>{act.wrong}</>}</section>
    {answer && <section className="panel"><h2>The answer</h2><p className="note">Sent on {when(data.answered_at)}. The customer keeps it in the chat.</p><Text cls="boxed" lang={answer.language}>{answer.text}</Text>{answer.original && <Fold title="What was written"><Text lang={answer.written_in}>{answer.original}</Text></Fold>}</section>}
    <section className="panel"><h2>What happened</h2><To href={`/conversations/${c.talk}`}>See what happened inside, step by step</To><h3>Who attended them</h3>
      {data.others.length ? <ul className="rows">{data.others.map(o => <li key={o.number} className="stack tight"><b>{o.team}, {o.by || "nobody took it"}</b><p className="note">Case {o.number}, {when(o.at)}. {o.state_says}</p><p>{o.needs}</p>{o.outcome && <p>How it ended: {o.outcome}</p>}{!!o.did.length && <ul>{o.did.map((x, n) => <li key={n}>{x}</li>)}</ul>}</li>)}</ul> : <p className="note">Only the chat. No person had a case of this conversation.</p>}
      <h3>What was tried</h3><Tries all={c.tried} /><h3>What they were told</h3>{c.told.length ? c.told.map((x, n) => <p key={n} className="quote small">{x}</p>) : <p className="note">No fixed text was shown to them. The conversation has the rest.</p>}</section>
    {!!c.checked.length && <section className="panel"><h2>Their data now, at {c.read_at}</h2>{c.checked.map(b => <Fold key={`${b.kind}/${b.id}`} title={b.name}><Facts rows={b.rows.map(r => [r.name, <>{r.value}{r.internal && <Secret />}</>])} /></Fold>)}</section>}</div>;
}
