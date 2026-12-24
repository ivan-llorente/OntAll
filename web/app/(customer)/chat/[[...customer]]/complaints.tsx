"use client";
// A formal complaint: the form, what is kept once it is sent, and how it goes, also on another day. The team writes the answer, and it stays here.
import { useEffect, useRef, useState } from "react";
import { Fold, Lang, Msg, Original, useSend, Ways } from "./shared";
import type { Complaint as Of, Speech, Told } from "./speech";
import type { Writing } from "./talk";

type Dates = { due?: string; next?: string; until?: string };
const by = (say: Speech, c: Dates) => c.due ? say.t("complaint_by", { date: say.date(c.due) }) : say.t("complaint_no_date");
const next = (say: Speech, c: Dates) => c.next ? [say.t("complaint_next", { body: c.next }), c.until && say.t("complaint_until", { date: say.date(c.until) })].filter(Boolean).join(" ") : "";
const Next = ({ of }: { of: Dates }) => { const text = next(Lang().say, of); return text && <p>{text}</p>; };

/** What is sent is what they are reading, with nothing added or taken away */
export function Complaining({ id, c }: { id: number; c: Writing }) {
  const { talk, say } = Lang(), act = useSend(), [text, setText] = useState(c.text), [way, setWay] = useState(""), box = useRef<HTMLTextAreaElement>(null);
  useEffect(() => { box.current!.focus({ preventScroll: true }); }, []);
  const send = () => text.trim() && act.send(async () => {
    const r = await talk.call<Of & { hidden?: string }>("complain", { text, ...(c.languages ? { answers: way } : {}) });
    if (r.hidden) { setText(r.hidden); throw new Error("hidden"); }      // they see how it is now, and send it again
    talk.complained(id, r);
  }, e => e.message === "hidden" ? "hidden" : "failed");
  return <Msg id={id} cls="fixed wide"><div className="change"><form className="stack" onSubmit={e => { e.preventDefault(); send(); }}><h3>{say.t("complain")}</h3><label className="field"><span>{say.t("what_happened")}</span><textarea ref={box} rows={6} maxLength={4000} required readOnly={act.busy} value={text} onChange={e => setText(e.target.value)} /></label>
    {c.languages && <Ways all={c.languages} language={c.language} now={way} set={setWay} />}<p>{say.t("complaint_review")}</p><p>{by(say, c)}</p><Next of={c} />{act.wrong}
    <div className="row"><button className="main" disabled={act.busy}>{say.t("send_complaint")}</button><button type="button" onClick={() => { talk.remove(id); talk.back(); }}>{say.t("not_now")}</button></div></form></div></Msg>;
}

/** To keep: the number, the date and the words */
export function Receipt({ id, r }: { id: number; r: Of }) {
  const { say } = Lang(), [copied, setCopied] = useState(false), words = useRef<HTMLParagraphElement>(null), title = say.t("complaint_number", { number: r.number }), when = say.date(r.at, Intl.DateTimeFormat().resolvedOptions().timeZone);
  const copy = async () => { try { await navigator.clipboard.writeText([title, when, r.text, by(say, r), next(say, r)].filter(Boolean).join("\n\n")); setCopied(true); } catch { getSelection()!.selectAllChildren(words.current!); } };      // without permission, at least it is selected
  return <Msg id={id} cls="fixed wide"><div className="change"><div className="stack"><p tabIndex={-1}>{title}</p><p>{when}</p><p className="said-text boxed" ref={words}>{r.text}</p><How number={r.number} /><div className="row"><button type="button" onClick={copy}>{say.t("copy")}</button><p className="note small" role="status">{copied && say.t("copied")}</p></div></div></div></Msg>;
}
/** One that there was already */
export function Complaint({ id, number }: { id: number; number: string }) {
  const { say, now } = Lang(), c = now.complaints[number];
  return <Msg id={id} cls="fixed wide"><div className="change"><div className="stack"><p>{say.t("complaint_number", { number })}</p><Fold title={say.date(c.at)}><p className="said-text">{c.text}</p></Fold><How number={number} /></div></div></Msg>;
}

const Words = ({ of: m }: { of?: Told | null }) => m && <><p className="said-text" lang={m.language}>{m.text}</p><Original of={m} block /></>;
/** How it is now. A day that has passed is not promised */
function How({ number }: { number: string }) {
  const { say, now } = Lang(), c = now.complaints[number], when = !c.late && <p>{by(say, c)}</p>;
  return <div className="stack" tabIndex={-1} data-complaint={number}>{c.state === "answered" ? <><p className="strong">{say.t("complaint_answered")}</p><Words of={c.answer} /></> : c.state === "waiting_customer" ? <><p className="strong">{say.t("complaint_waiting")}</p><Words of={c.question} /><Answering number={number} />{when}</>
    : <><p>{say.t(c.state === "looking" ? "complaint_looking" : "complaint_review")}</p>{when}<Next of={c} /></>}</div>;
}
/** What they write here reaches the team, whatever the conversation in which they are now */
function Answering({ number }: { number: string }) {
  const { talk, say } = Lang(), act = useSend(), [text, setText] = useState("");
  const send = () => text.trim() && act.send(async () => { talk.status((await talk.call<{ complaints: Of[] }>("complaint_reply", { number, text })).complaints); talk.after(() => document.querySelector<HTMLElement>(`[data-complaint="${CSS.escape(number)}"]`)?.focus()); talk.watch(); });
  return <form className="stack" onSubmit={e => { e.preventDefault(); send(); }}><label className="field">{say.t("write")}<textarea rows={3} maxLength={4000} required value={text} onChange={e => setText(e.target.value)} /></label>{act.wrong}<div className="row"><button className="main" disabled={act.busy}>{say.t("send")}</button></div></form>;
}
