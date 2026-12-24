"use client";
// Each thing that is said in the conversation of a customer. What has been said stays in its language, and what is of the page changes with it.
import { type ReactNode, useEffect, useRef, useState } from "react";
import { Change, Correct } from "@/parts/change";
import { Facts } from "@/parts/parts";
import { Complaining, Complaint, Receipt } from "./complaints";
import { Requested } from "./request";
import { Fold, Lang, Msg, Original, Simulated, useSend } from "./shared";
import type { Ended, Item, Piece, Question } from "./talk";

type Of<K extends Item["kind"]> = Extract<Item, { kind: K }>;
export function Message({ item: x }: { item: Item }) {
  const { talk, say, now: { page } } = Lang(), { id } = x;
  switch (x.kind) {
    case "text": return <Msg id={id} cls={x.cls} who={x.who}><span lang={x.lang}>{x.text}</span></Msg>;
    case "fixed": return <Msg id={id}><span>{say.t(x.name, x.blanks?.(say))}</span></Msg>;
    case "ended": return <End id={id} r={x.ended} lang={x.lang} />;
    case "question": return <Asked x={x} />;
    case "prepared": return <Prepared x={x} />;
    case "colleague": return <Msg id={id} cls="person" who="person"><b>{say.t("from_person", { department: say.own(x.names) })}</b><span lang={x.message.language}>{x.message.text}</span><Original of={x.message} /></Msg>;
    case "under": return <Under x={x} />;
    case "options": return <div className={x.teams ? "row choice teams" : "row choice"} data-item={id}>{x.all.map((b, n) => <button key={n} type="button" className={b.main ? "main" : ""} onClick={b.run}>{b.label ? say.own(b.label) : say.t(b.name!)}</button>)}</div>;
    case "contact": return <Contact x={x} />;
    case "request": return <Requested id={id} r={x.request} team={x.team} />;
    case "complaining": return <Complaining id={id} c={x.writing} />;
    case "receipt": return <Receipt id={id} r={x.receipt} />;
    case "complaint": return <Complaint id={id} number={x.number} />;
    case "simulated": { const company = `?${new URLSearchParams({ company: page!.company })}`;
      return <Simulated><span>{page!.as ? "Simulated sign-in: nobody has signed in." : `Simulated sign-in: you are ${page!.customer}.`}</span><a href={`/chat${company}`}>Change</a><a href={`${page!.as ? "/bench" : `/bench/${encodeURIComponent(talk.customer)}`}${company}`}>Test bench</a></Simulated>; }
  }
}

/** How a change ended, in the words of the code. The time is the one of the customer's country */
function End({ id, r, lang }: { id: number; r: Ended; lang: string }) {
  const { say } = Lang();
  return r.card ? <Msg id={id} cls="fixed wide"><Change card={r.card} lang={lang}><p>{r.text}</p></Change></Msg> : <Msg id={id} cls={`fixed ended ${r.state}`}><span lang={lang}>{r.text}</span>{r.at && <small>{say.t("read_at", { time: r.at })}</small>}</Msg>;
}

/** The card, or the text if there is none, with what can be pressed or what was chosen */
function Card({ q, lang, answer, children }: { q: Question; lang: string; answer?: string | null; children: ReactNode }) {
  const { say } = Lang(), place = <div className="stack">{answer === undefined ? children : <p className="note">{answer === null ? say.t("not_confirmed") : say.t("your_answer", { answer })}</p>}</div>;
  return q.card ? <Change card={q.card} lang={lang}>{place}</Change> : <div className="change" lang={lang}><p>{q.text}</p>{place}</div>;
}
type Press = [body: object, name: string, text?: string, cls?: string];
const VERIFY: Press[] = [[{ yes: true }, "verify_yes", undefined, "main"], [{ yes: false, failed: true }, "verify_fail"], [{ yes: false, silent: true }, "verify_silent"], [{ yes: false }, "cancel"]];
const Presses = ({ all, lang, press }: { all: Press[]; lang: string; press: (body: object, chosen: string) => void }) => { const { say } = Lang(); return all.map(([body, name, text, cls]) => <button key={name} type="button" className={cls} lang={text && lang} onClick={() => press(body, text ?? say.t(name))}>{text ?? say.t(name)}</button>); };

/** What the assistant asks. The card stays in the conversation, without its buttons and with what was chosen */
function Asked({ x: { id, question: q, lang, answer } }: { x: Of<"question"> }) {
  const { talk, say, now: { page } } = Lang(), [correcting, setCorrecting] = useState(false), other = useRef<HTMLButtonElement>(null), change = q.card?.change, press = (body: object, chosen: string) => talk.answer(id, body, chosen);
  return <Msg id={id} cls="fixed wide"><Card q={q} lang={lang} answer={answer}>{q.kind === "country" ? <div className="row">{Object.entries(page!.markets!).map(([m, names]) => <button key={m} type="button" onClick={() => talk.country(m, id)}>{say.own(names)}</button>)}</div>
    : correcting && change ? <Correct change={change} texts={{ send: say.t("send"), cancel: say.t("cancel") }} send={(value, written) => press({ yes: false, change: value }, `${change.label}: ${written}`)} back={() => { setCorrecting(false); talk.after(() => other.current?.focus()); }} />
    : <div className="row">{q.kind === "verify" ? <Presses all={VERIFY} lang={lang} press={press} /> : <><Presses all={[[{ yes: true }, "confirm_yes", q.card?.go, "main"]]} lang={lang} press={press} />{change && <button type="button" ref={other} lang={lang} onClick={() => { setCorrecting(true); talk.after(() => talk.down()); }}>{change.label}</button>}<Presses all={[[{ yes: false }, "confirm_no"]]} lang={lang} press={press} /></>}</div>}</Card></Msg>;
}
function Prepared({ x }: { x: Of<"prepared"> }) {
  const { talk, say } = Lang(), act = useSend(), all: Press[] = x.question.kind === "verify" ? VERIFY.map(([body, ...more]) => ["failed" in body ? { failed: true } : "silent" in body ? { silent: true } : body, ...more]) : [[{ yes: true }, "confirm_yes", x.question.card?.go, "main"], [{ yes: false }, "confirm_no"]];
  return <Msg id={x.id} cls="fixed wide" who="person"><b>{say.t("prepared", { department: say.own(x.names) })}</b><Card q={x.question} lang={x.lang} answer={x.answer}><div className="row"><Presses all={all} lang={x.lang} press={(body, chosen) => act.send(() => talk.confirm(x, body, chosen))} /></div>{act.wrong}</Card></Msg>;
}

/** What goes below a reply: where it comes from, that it is not right, and the same in easier words */
function Under({ x: { id, reply: r } }: { x: Of<"under"> }) {
  const { talk, say, now: { latest } } = Lang();
  return <div className="under" data-item={id}>{r.options && <div className="row ways"><button type="button" onClick={() => talk.person({ manager: true })}>{say.t("manager")}</button><button type="button" onClick={() => talk.complain()}>{say.t("complain")}</button></div>}
    {!r.sources.length && !!r.looked.length && <p className="note small">{say.t("looked_at", { topics: r.looked.join(", ") })}</p>}
    <div className="row">{!!r.sources.length && <Fold title={say.t("source")}>{r.sources.map((p, n) => <Source key={n} p={p} />)}</Fold>}<Wrong message={r.message} />{latest === id && <button type="button" className="plain" onClick={() => talk.simpler()}>{say.t("simpler")}</button>}</div></div>;
}
/** A piece, as it was written, in English */
function Source({ p }: { p: Piece }) {
  const { say } = Lang(), terms = Object.entries(p.terms);
  return <div className="stack boxed"><div className="stack" lang="en"><h3>{p.name}</h3><p>{p.text}</p>{!!terms.length && <Facts rows={terms.map(([k, v]) => [k.replaceAll("_", " "), String(v)])} />}</div>
    <p className="note small">{[say.country(), say.t("original"), p.reviewed && say.t("reviewed", { date: say.date(p.reviewed) })].filter(Boolean).join(" · ")}</p>{p.links.map(x => <a key={x} href={x} target="_blank" rel="noopener noreferrer">{say.t("public_source")}</a>)}</div>;
}
/** Says that a reply is not right. This is not a complaint */
function Wrong({ message }: { message: number }) {
  const { talk, say } = Lang(), act = useSend(), [kind, setKind] = useState(""), [note, setNote] = useState(""), [done, setDone] = useState(false), thanks = useRef<HTMLDivElement>(null);
  useEffect(() => { if (done) thanks.current!.focus(); }, [done]);
  if (done) return <div className="stack boxed" ref={thanks} tabIndex={-1}><p>{say.t("thanks")}</p><button type="button" onClick={() => talk.person({})}>{say.t("ask_person")}</button></div>;
  return <Fold title={say.t("not_right")}><form className="stack boxed" onSubmit={e => { e.preventDefault(); act.send(async () => { await talk.call("report", { message, kind, note }); setDone(true); }); }}>
    <fieldset><legend>{say.t("what_wrong")}</legend>{["not_true", "no_answer", "not_clear"].map(k => <label key={k} className="check"><input type="radio" name={`wrong-${message}`} value={k} required checked={k === kind} onChange={() => setKind(k)} /><span>{say.t(k)}</span></label>)}</fieldset>
    <label className="field"><span>{say.t("note")}</span><textarea rows={2} maxLength={1000} value={note} onChange={e => setNote(e.target.value)} /></label>{act.wrong}<div className="row"><button className="main" disabled={act.busy}>{say.t("send")}</button></div>
    {talk.who === "customer" && <div className="row"><p className="note small">{say.t("wants_answer")}</p><button type="button" onClick={() => talk.complain()}>{say.t("complain")}</button></div>}</form></Fold>;
}

/** Where to call somebody who is not identified */
function Contact({ x }: { x: Of<"contact"> }) {
  const { talk, say } = Lang(), act = useSend(), [name, setName] = useState(""), [phone, setPhone] = useState(""), first = useRef<HTMLInputElement>(null), form = useRef<HTMLFormElement>(null);
  useEffect(() => { if (x.call === "urgent") first.current!.focus({ preventScroll: true }); }, []);
  const send = () => act.send(async () => talk.contacted(x.id, await talk.call<object>(x.call, { ...x.body, name, phone })), e => { talk.after(() => form.current?.querySelector("button")!.scrollIntoView({ block: "nearest" })); return e.message === "400" ? "contact_wrong" : "failed"; });
  return <form className="stack boxed" data-item={x.id} ref={form} onSubmit={e => { e.preventDefault(); send(); }}><p>{say.t("contact")}</p>
    <label className="field"><span>{say.t("contact_name")}</span><input ref={first} type="text" autoComplete="name" maxLength={100} required value={name} onChange={e => setName(e.target.value)} /></label>
    <label className="field"><span>{say.t("contact_phone")}</span><input type="tel" autoComplete="tel" maxLength={25} required value={phone} onChange={e => setPhone(e.target.value)} /></label>{act.wrong}<div className="row"><button className="main" disabled={act.busy}>{say.t("send")}</button></div></form>;
}
