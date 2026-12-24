"use client";
// One case, /cases/<case>: what is known, what was said and what can be done.
// What code has checked, what the customer has said and what the AI writes are never together. The server decides everything; this only shows it.
import { useRouter } from "next/navigation";
import { type ReactNode, useRef, useState } from "react";
import { Screen, useRest } from "@/frame/screen";
import type { Desk, Refused } from "@/lib/desk";
import { many } from "@/lib/words";
import { Crumbs, Fold, useAct, useAfter, useEvery } from "@/parts/parts";
import { To } from "@/parts/to";
import { Doing } from "../doing";
import { Conversation } from "../reply";
import { type Ask, type Case, decided, EVERY, fresh, Secret, TAG, Tries, type Update, useLit } from "../shared";

export default function Page() {
  const id = useRest()[0], router = useRouter();
  return <Screen name="cases" exact={false} load={async desk => {
    const got = await desk.call<Case>("case_get", { case: id });
    if (got.complaint) { router.replace(desk.address(`/complaints/${encodeURIComponent(got.complaint.number)}`)); return new Promise<Case>(() => {}); }      // it has a page of its own
    return got;
  }}>{(desk, data) => <One desk={desk} id={id} first={data} />}</Screen>;
}

function One({ desk, id, first }: { desk: Desk; id: string; first: Case }) {
  const [data, setData] = useState(first), [turn, setTurn] = useState(0), now = useRef(first), heading = useRef<HTMLHeadingElement>(null), again = useRef<HTMLButtonElement>(null), act = useAct(), after = useAfter(), { box, lit, light } = useLit();
  const take = (got: Case) => { now.current = got; setData(got); };
  const ask: Ask = async (name, given = {}) => {
    try { return await desk.call(name, { case: id, before: now.current.read, ...given }); } catch (e) {
      const { status, now: more } = e as Refused & { now?: { may_ask?: boolean } };
      if (status === 409 && !more?.may_ask && desk.alive()) try { take(await desk.call<Case>("case_get", { case: id, before: now.current.read })); } catch { /* the first reason is the one that matters */ }
      throw e;
    }
  };
  const update: Update = (got, said) => { if (!desk.alive()) return; take(got); setTurn(n => n + 1); if (said) desk.say(said); };
  useEvery(EVERY, async () => {      // whether the customer has answered. Whoever has a form open does not lose it
    if (!desk.alive() || !now.current.mine || !now.current.acts) return;
    try {
      const got = await desk.call<Case>("case_get", { case: id, before: now.current.read }), had = now.current; if (!desk.alive()) return;
      const { messages, ...rest } = fresh(got), writing = box.current?.querySelector(".doing :is(input,textarea)"), next = { ...had, messages, state: got.state, ...(writing ? {} : rest) }; take(next);
      if (decided(next) !== decided(had)) desk.say("There is something new about what you asked for."); if (messages.at(-1)?.id !== had.messages.at(-1)?.id) desk.say("There is something new in the conversation.");
    } catch { /* the next time */ }
  });
  const read = () => act.run(async () => { const got = await ask<Case>("case_get"); update(got, got.changed.length ? `${many(got.changed.length, "thing")} changed.` : "Nothing has changed."); after(() => again.current?.focus()); });
  return <>
    <div className="stack"><Crumbs><To href="/cases">Cases</To></Crumbs>
      <div className="head"><div><h1 ref={heading} tabIndex={-1}>{data.title}</h1><p className="note">Case {data.number}. {data.team}. {data.assigned ? data.mine ? "You have it" : `${data.assigned} has it` : "Nobody has it"}</p>
          <div className="row">{data.labels.map(x => <span key={x} className="label">{x}</span>)}{data.kind === "urgent" && <span className="tag bad">Urgent</span>}{data.due && <span className={`tag ${data.overdue ? "bad" : "wait"}`}>{data.overdue ? data.due : `Answer before ${data.due}`}</span>}{data.state !== "open" && <span className={`tag ${TAG[data.state]}`}>{data.state_says}</span>}</div></div>
        {data.can_take && <button type="button" className="main" disabled={act.busy} onClick={() => act.run(async () => { update(await ask("case_take"), "The case is yours."); after(() => heading.current?.focus()); })}>Take it</button>}</div>{act.wrong}
      {!!data.secret.length && <div className="notice bad">{data.secret.map(x => <p key={x}><b>{x}</b></p>)}</div>}
      {data.stop && <div className="notice"><p>{data.stop}</p>{data.outcome && <p>What was agreed: {data.outcome}</p>}</div>}</div>
    <div className="attending"><Known data={data} again={<button type="button" className="again" ref={again} onClick={read}>Read again</button>} />
      <Conversation desk={desk} id={id} data={data} ask={ask} update={update} light={light} />
      <div className="stack wide" ref={box}><Doing desk={desk} data={data} ask={ask} update={update} lit={lit} turn={turn} reload={() => ask("case_get")} /></div></div></>;
}

/** What happened in the chat: what is checked, apart from what the customer says */
function Known({ data, again }: { data: Case; again: ReactNode }) {
  const block = (name: string, inside: ReactNode) => <section className="panel"><h3>{name}</h3>{inside}</section>, none = (text: string) => <p className="note">{text}</p>, first = data.checked.filter(b => b.target || b.kind === "customer"), rest = data.checked.filter(b => !first.includes(b)), e = data.earlier;
  const thing = (b: Case["checked"][number]) => <div key={`${b.kind}/${b.id}`} className="stack tight"><h4>{b.name}</h4><dl className="facts">{b.rows.map(r => { const now = data.changed.some(x => x.thing === `${b.kind}/${b.id}` && x.field === r.field); return [<dt key={r.field}>{r.name}</dt>, <dd key={`${r.field} is`} className={now ? "changed" : undefined}>{r.value}{now && <span className="tag wait">Changed</span>}{r.internal && <Secret />}</dd>]; })}</dl></div>;
  return <div className="stack wide"><h2>What happened in the chat</h2>
    {block("Asks for", <><p>{data.asks.text}</p><p className="note small">{data.asks.by_model ? "Summed up by the AI. It may be wrong." : "Written by code."}</p></>)}
    <section className="panel read"><header><h3>Checked at {data.read_at}</h3>{again}</header><div role="status">{!!data.changed.length && <div className="notice"><div><b>It has changed since you read it</b><ul>{data.changed.map((x, n) => <li key={n}>{x.name}: {x.before}, and now {x.now}</li>)}</ul></div></div>}</div>
      {data.checked.length ? <>{first.map(thing)}{!!rest.length && <Fold title={`${many(rest.length, "more thing")} of theirs`}>{rest.map(thing)}</Fold>}</> : none(data.known ? "There is no data." : "It is not known who writes, so there is no data of any customer.")}</section>
    {block("Said by the customer, not checked", <>{data.said.length ? data.said.map((x, n) => <div key={n}>{x.what && <p className="note small">{x.what}</p>}<p className="quote small">{x.text}</p></div>) : none("Nothing apart from the conversation.")}{data.contact && <p>How to reach them: {Object.values(data.contact).filter(Boolean).join(", ")}</p>}</>)}
    {block("What was tried", <Tries all={data.tried} />)}
    {block("Already told", data.told.length ? data.told.map((x, n) => <p key={n} className="quote small">{x}</p>) : none("No fixed text has been shown to them."))}
    {e && block(`Before, in ${e.team}`, <><p>{e.by || "Nobody"} passed it, from the case {e.number}: {e.outcome}</p>{!!e.did.length && <ul>{e.did.map((x, n) => <li key={n}>{x}</li>)}</ul>}</>)}</div>;
}
