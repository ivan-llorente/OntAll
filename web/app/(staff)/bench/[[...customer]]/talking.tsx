"use client";
// How a conversation of the test bench is shown: the messages, the box to write and, beside them, what happened inside.
import { type ReactNode, useEffect, useRef, useState, useSyncExternalStore } from "react";
import type { Model } from "@/lib/desk";
import { words } from "@/lib/words";
import { type Card, Change, Correct } from "@/parts/change";
import { NoModel } from "@/parts/parts";
import { To } from "@/parts/to";
import { Rows } from "@/parts/trace";
import type { Ended, Item, Talk } from "./talk";

const SYSTEM = [["answers", "answers"], ["refuses", "refuses the change"], ["silent_done", "does not answer, but does it"], ["silent_not_done", "does not answer and does not do it"]];     // what the simulated system can be told

export function Talking({ own, model, ideas, hello, children }: { own: Talk; model: Model; ideas: string[]; hello: string; children: (answers: number) => ReactNode }) {
  const now = useSyncExternalStore(own.listen, () => own.now), { items, busy } = now, said = useRef<HTMLDivElement>(null), text = useRef<HTMLTextAreaElement>(null), was = useRef({ busy, on: null as Element | null });
  useEffect(() => { said.current!.scrollTop = said.current!.scrollHeight; }, [items, busy]);
  useEffect(() => {      // once it has answered, whoever has not gone elsewhere can write again
    const { activeElement: on, body } = document;
    if (was.current.busy && !busy && (on === body || on === was.current.on)) text.current!.focus();
    was.current = { busy, on };
  }, [busy]);
  return <div className="split">
    <section className="talk" aria-label="Conversation">
      <div className="said" ref={said} tabIndex={0} aria-live="polite" aria-label="Messages"><p className="event">{hello}</p>{items.map(x => <Message key={x.id} own={own} item={x} busy={busy} system={now.system} />)}{busy && <div className="msg" aria-label="The assistant is writing"><span>…</span></div>}</div>
      <div className="write">{model.ready ? <div className="ideas" role="group" aria-label="Examples">{ideas.map(x => <button key={x} type="button" disabled={busy} onClick={() => own.say(x)}>{x}</button>)}</div> : <NoModel engine={model} />}
        <form onSubmit={e => { e.preventDefault(); own.say(now.text); }}><textarea ref={text} aria-label="Message" placeholder="Write a message" disabled={busy || !model.ready} value={now.text} onChange={e => own.set({ text: e.target.value })}
          onKeyDown={e => { if (e.key === "Enter" && !e.shiftKey && !e.nativeEvent.isComposing) { e.preventDefault(); own.say(now.text); } }} /><button className="main" disabled={busy || !model.ready}>Send</button></form></div></section>
    <section className="inside stack" tabIndex={0} aria-label="What happened inside"><h2>What happened inside</h2><p className="note small">{now.identity}</p>
      {!now.inside.length && <p className="note">The topics it opens, the decisions of the code and the actions will appear here.</p>}<ol className="trace">{now.inside.map((x, n) => "turn" in x ? <li key={n} className="turn">{x.turn}</li> : <Rows key={n} all={x.events} cases />)}</ol>{children(now.answers)}</section></div>;
}

type Of<K extends Item["kind"]> = Extract<Item, { kind: K }>;
function Message({ own, item: x, busy, system }: { own: Talk; item: Item; busy: boolean; system: string }) {
  if (x.kind === "said") return <div className={`msg ${x.cls}`}><span>{x.text}</span>{x.approved && <small>Approved text, added by code</small>}</div>;
  if (x.kind === "stopped") return <p className="notice bad">{x.says}. <To href={`/content/${x.piece.kind}/${encodeURIComponent(x.piece.id)}`}>See what is stopped</To></p>;
  if (x.kind === "ended") return <End r={x.ended} />;
  return x.kind === "question" ? <Asked own={own} item={x} busy={busy} system={system} /> : <Sending own={own} item={x} busy={busy} />;
}
function End({ r }: { r: Ended }) {
  const note = <small>{r.at && `Read again at ${r.at}. `}Written by code</small>;
  return <div className={`msg fixed ended ${r.state}`}>{r.card ? <Change card={r.card}><p>{r.text}</p>{note}</Change> : <><span>{r.text}</span>{note}</>}</div>;
}

/** What the customer has to confirm, or to prove, with the buttons that simulate how the systems around answer */
function Asked({ own, item, busy, system }: { own: Talk; item: Of<"question">; busy: boolean; system: string }) {
  const [correcting, setCorrecting] = useState(false), other = useRef<HTMLButtonElement>(null), { question: q, answer } = item, verify = q.kind === "verify", c = q.card;
  const press = (name: string, body: object, cls?: string) => <button type="button" className={cls} disabled={busy} onClick={() => own.choose(item.id, name, verify ? body : { ...body, system })}>{name}</button>;
  const behaves = !verify && <label className="field small"><span>Simulation: when asked, the company's system</span><select disabled={busy} value={system} onChange={e => own.set({ system: e.target.value })}>{SYSTEM.map(([k, name]) => <option key={k} value={k}>{name}</option>)}</select></label>;
  const place = answer !== undefined ? <div><p className="note">{answer ? `Answer: ${answer}` : "Not confirmed"}</p></div>
    : correcting && c?.change ? <div className="stack"><Correct change={c.change} texts={{ send: "Send", cancel: "Cancel" }} send={(value, shown) => own.choose(item.id, `${c.change!.label}: ${shown}`, { yes: false, change: value })} back={() => { setCorrecting(false); setTimeout(() => other.current?.focus()); }} /></div>
    : <div className="stack"><div className="row">{press(verify ? "Verify in the app (simulated)" : c?.go || "Confirm", { yes: true }, "main")}{verify && <>{press("Fail the check (simulated)", { yes: false, failed: true })}{press("The service does not answer (simulated)", { yes: false, silent: true })}</>}
      {!verify && c?.change && <button type="button" ref={other} disabled={busy} onClick={() => setCorrecting(true)}>{c.change.label}</button>}{press(verify ? "Cancel" : "Do nothing", { yes: false })}</div>{behaves}</div>;
  const small = <small>{words(q.action)} on {q.target}{Object.entries(q.parameters).map(([k, v]) => `, ${words(k)}: ${v}`).join("")}</small>;
  return <div className="msg fixed wide">{c ? <Change card={c as Card}>{small}{place}</Change> : <div className="change"><p>{q.text || (verify ? "Identity check needed." : "Please confirm.")}</p>{small}{place}</div>}</div>;
}

const named = (language: string) => language === "translation" ? "Their language, with automatic translation" : new Intl.DisplayNames("en", { type: "language" }).of(language);
/** What a person will take. Nobody has it until the customer sends it */
function Sending({ own, item, busy }: { own: Talk; item: Of<"request">; busy: boolean }) {
  const { request: r, answer } = item, [language, setLanguage] = useState(r.languages?.[0] ?? null), [sending, setSending] = useState(false), [wrong, setWrong] = useState("");
  const send = async () => { setSending(true); setWrong(""); try { await own.send(item.id, r, language); } catch (e) { setWrong((e as Error).message); setSending(false); } };
  return <div className="msg fixed wide"><div className="change"><p>{r.sent ? `Sent. Number ${r.number}` : `A request for ${r.names.en}. Nobody has it until the customer sends it.`}</p>
    {answer !== undefined ? <p className="note">{answer}</p> : <div className="stack">{r.languages && <label className="field small"><span>The team does not speak their language. They want to write in</span><select disabled={busy} value={language!} onChange={e => setLanguage(e.target.value)}>{r.languages.map(x => <option key={x} value={x}>{named(x)}</option>)}</select></label>}
      {(!r.sent || r.languages) && <div className="row"><button type="button" className="main" disabled={busy || sending} onClick={send}>{r.sent ? "Choose the language" : "Send request"}</button></div>}{wrong && <p className="wrong" role="alert">{wrong}</p>}</div>}</div></div>;
}
