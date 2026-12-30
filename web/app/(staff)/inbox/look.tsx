"use client";
// What is somebody's to look at without signing: each kind of notice says what has happened, and what can be done.
import { type ReactNode, useRef, useState } from "react";
import type { Desk } from "@/lib/desk";
import { and, many, or, when } from "@/lib/words";
import { type Clash, Disagree } from "@/parts/clash";
import { Asked, type Notice as Differs } from "@/parts/disagree";
import { Area, type Level, Risk, useAct, useAfter } from "@/parts/parts";
import { Words } from "@/parts/invented";
import { type Stop, Stopped } from "@/parts/stopping";
import { To } from "@/parts/to";
import { type Notice, Together } from "./expiring";

type Because = { role: string; review?: string | null; rule?: string | null };
type Base = { title: string; at: string; by: string; kind: string; card: string; can_draft?: boolean; because?: Because | null };
type Test = Base & { item: string; markets: string[] };
type Answered = Base & (
  | { what: "change"; draft: number; risk: Level; keys: (keyof typeof AS)[]; reason: string }
  | { what: "question"; question: number; text: string; language: string; original: string; note: string }
  | { what: "lost"; lost: number; text: string; why: string; document?: string; country?: string }
  | { what: "report"; market?: string; fault?: string; harm?: boolean; n: number; care?: number; country?: string; says: string; notes: string[]; hidden?: number }
  | { what: "finding"; finding: number; text: string });
type Late = Base & { what: "late"; draft: number; on: string; why: string };
type Variant = Base & { what: "variant"; country: string; market: string; decides?: boolean; who: string[]; late?: boolean };
type Signal = Base & { what: "signal"; signal: number; says: string; known: string; invented?: boolean; source?: boolean; self?: boolean; draft?: number };
export type Look = Flow | Version | Answered | Late | Variant | Signal | Notice
  | Base & { what: "access" | "access_review"; person?: string; notice?: string; says: string; n: number; reason?: string; decides?: string }
  | Test & { what: "failure"; experiment: number; reading?: boolean; back?: { by: string; why: string }; correct?: string; cause?: string; why?: string }
  | Test & { what: "test"; changes: keyof typeof CHANGES; refused: string | null; why?: string }
  | Base & { what: "check"; draft: number; n: number }
  | Base & { what: "clash"; clash: number; topic: string; asks: boolean; full: Clash; says: string; document?: { id: number; name: string } }
  | Base & { what: "disagree"; draft: number; note: string; says: Record<"published" | "mine" | "right", string>; full: Differs }
  | Base & Omit<Stop, "id"> & { what: "stop"; stop: number; late?: boolean }
  | Base & { what: "customer"; customer: number; draft: number; asks: string; country: string; sentence: string[]; says: string; sources: { name: string }[] }
  | Base & { what: "not_sent"; draft: number; says: string }
  | Base & { what: "restored"; request: number; version: number; signed_by: string; reason: string };
type Flow = Base & { what: "flow"; case: string; number: string; customer?: string; country: string; team: string; why: string; says: string[] };
type Version = Base & { what: "version"; backend: string; version: string; before?: string; team: string; wrote: boolean };
type Again = (said?: string) => Promise<void>;

const AS = { owner: "you are an owner of its department", market: "it changes in a country of yours", risk: "it is high risk", language_reviewer: "you review its language" };
const CHANGES = { form: "a correction of how this test is written", fact: "a correction of the fact that this test asks for", new: "a new question", withdrawal: "to withdraw this question" };
const piece = (r: { kind: string; card: string }) => `/content/${r.kind}/${encodeURIComponent(r.card)}`;

/** A row: its name, its tags and what it says */
const Row = ({ name, tag, cls = "tag other", tags, children }: { name: ReactNode; tag: string; cls?: string; tags?: ReactNode; children: ReactNode }) => <li className="stack tight"><div className="row found"><h3>{name}</h3><span className={cls}>{tag}</span>{tags}</div>{children}</li>;

/** Why it is in their list: the role with which they get it and, if a review of the company says so, its rule */
const Why = ({ b }: { b?: Because | null }) => b ? <p className="note">You get it as {b.role}. {b.review ? <To href={`/content/review/${encodeURIComponent(b.review)}`}>{b.rule}</To> : b.rule}{b.rule && "."}</p> : null;

export function Seen({ desk, r, markets, again }: { desk: Desk; r: Look; markets: Record<string, string>; again: Again }) {
  const place = (r: Test) => <p className="note">{[markets[r.markets[0]], when(r.at)].filter(Boolean).join(", ")}.</p>;
  switch (r.what) {
    case "expires": return <Together desk={desk} r={r} again={again} />;
    case "access": case "access_review": return <Row name={<To href={r.person ? `/access/${encodeURIComponent(r.person)}` : "/access"}>{r.title}</To>} tag={r.person ? "Permission" : "Review"}>
      {r.notice && <p className="notice">{r.notice}</p>}<p>{r.person ? r.says : `${many(r.n, "permission")} ${r.n === 1 ? "waits" : "wait"} for an answer: keep, reduce or remove.`}</p>{r.reason && <p className="quote">{r.reason}</p>}
      <p className="note">{r.person ? `${r.by} asked for it, ${when(r.at)}. ${r.decides ? `${r.decides} decides, and you note the answer.` : "You decide."}` : "What nobody answers in 10 working days is suspended."}</p></Row>;
    case "signal": return <Row name={<To href={`/quality/${r.signal}`}>{r.title}</To>} tag="Seen in conversations" tags={r.invented && <span className="tag">Invented</span>}>
      <p>{r.says}. {r.known}</p>{r.source && <p>There is a draft with what customers asked, and nobody has written the answer. You are asked which source has it.</p>}<p className="note">{r.self ? "You took it" : `${r.by} gave it to you`}, {when(r.at)}.</p>
      {r.draft && <div className="row"><To className="button" href={`/drafts/${r.draft}`}>{r.source ? "Write the answer, with its source" : "See the draft"}</To></div>}</Row>;
    case "variant": return <Row name={<To href={`/markets/${r.kind}/${encodeURIComponent(r.card)}`} more={{ market: r.market }}>“{r.title}” in {r.country}</To>} tag="The original has changed">
      <p>{r.decides ? `${r.country} has its own text, and it stays as it is until you decide what is adopted.` : `Nobody has decided what ${r.country} does with the new original${r.who.length ? `. It is for ${or(r.who)}` : ", and nobody reviews that country now"}.`}</p><p className="note">Since {when(r.at)}.{r.late && " More than ten working days ago."}</p></Row>;
    case "failure": return <Row name={<To href={`/experiments/${r.experiment}/${encodeURIComponent(r.item)}`}>{r.title}</To>} tag="Failure of a test">
      <p>{r.reading ? "You have been asked to read the reply, because you know its language, and to say whether it is correct." : r.back ? `${r.back.by} says that it is not theirs: “${r.back.why}”.` : r.correct === "yes" ? "The reply is correct, so the suspect is the test."
        : r.cause ? `Cause: ${r.cause.toLowerCase()}.${r.why ? ` “${r.why}”` : ""}` : r.correct === "unknown" ? "Nobody knows yet whether the reply is correct." : "The reply is not correct. The cause is still to be said."}</p>{place(r)}</Row>;
    case "test": return <Row name={<To href={`/tests/${encodeURIComponent(r.item)}`}>{r.title}</To>} tag="Test">      {/* a correction written by somebody else, or one's own that was not accepted */}
      <p>{r.refused !== null ? `${r.by} did not accept ${CHANGES[r.changes].replace(/^(a|to) /, "your proposal: $1 ")}. “${r.refused}”` : `${r.by} proposes ${CHANGES[r.changes]}. It counts once you accept it.${r.why ? ` “${r.why}”` : ""}`}</p>{place(r)}</Row>;
    case "check": return <Row name={<To href={`/drafts/${r.draft}/check`}>{r.title}</To>} tag="Reserved question">
      <p>{many(r.n, "reserved question")} {r.n === 1 ? "gets" : "get"} worse with this draft of {r.by}, who cannot read {r.n === 1 ? "it" : "them"}. Send it back with a hint.</p><p className="note">{when(r.at)}.</p></Row>;
    case "clash": return <Unsure desk={desk} r={r} again={again} />;
    case "flow": return <Row name={<To href={`/flows/${r.case}`}>{r.title} {r.number}</To>} tag="A case that cannot go on" cls="tag bad">
      <p>{r.customer && `${r.customer}, `}{r.country}. {r.why}, since {when(r.at)}.</p>{r.says.map(x => <p key={x} className="quote">{x}</p>)}<Why b={r.because} /><div className="row"><To className="button" href={`/flows/${r.case}`}>Open the case</To></div></Row>;
    case "version": return <Row name={<To href={`/backends/${r.backend}`}>{r.title} {r.version}</To>} tag="New version of a service">
      <p>The service of {r.team} runs it since {when(r.at)}, and nobody has signed its cards. {r.before ? `Those of ${r.before} still count.` : "OntAll does not use it yet."}</p>{r.wrote && <p className="note">You have answered something in it, so somebody else signs it.</p>}<Why b={r.because} />
      <div className="row"><To className="button" href={`/backends/${r.backend}`}>{r.before ? "See what it changes" : "See its cards"}</To></div></Row>;
    case "disagree": return <Asked desk={desk} r={r} again={again} />;
    case "late": return <Row name={<To href={`/drafts/${r.draft}`}>{r.title}</To>} tag="Not published on its day" cls="tag bad">
      <p>It was signed for {r.on.split("-").reverse().join("/")}, and it did not fit any more. Customers still get what they had.</p><p className="quote">{r.why}</p><div className="row"><To className="button" href={`/drafts/${r.draft}`}>Open the draft</To></div></Row>;
    case "customer": return <Owner desk={desk} r={r} again={again} />;
    case "not_sent": return <Row name={<To href={`/drafts/${r.draft}`}>{r.title}</To>} tag="Not sent to be signed" cls="tag wait"><p>{r.says}</p><p className="note">{when(r.at)}.</p><div className="row"><To className="button" href={`/drafts/${r.draft}`}>Open the draft</To></div></Row>;
    case "stop": return <li className="stack tight"><Stopped s={{ ...r, name: r.title, id: r.stop }} far />{r.late && !r.taken && <p className="note">Nobody has taken it on in 15 minutes, so whoever covers its owner is told too.</p>}{r.reason && <p className="note">“{r.reason}”</p>}</li>;
    case "restored": return <Row name={<To href={piece(r)}>{r.title}</To>} tag="Emergency restore" cls="tag wait">
      <p>Version {r.version} is published again since {when(r.at)}. {r.by} asked for it and {r.signed_by} signed it, without the usual review.</p><p className="note">“{r.reason}”</p>
      <Done desk={desk} name="stop_seen" given={{ request: r.request }} text="I have looked at it" again={again} after={<To href={`/versions/${r.kind}/${encodeURIComponent(r.card)}`}>See its versions</To>} /></Row>;
    default: return <Answer desk={desk} r={r} again={again} />;
  }
}

/** The button of whoever has seen it, after which it leaves the list */
function Done({ desk, name, given, text, again, before, after }: { desk: Desk; name: string; given: object; text: string; again: Again; before?: ReactNode; after?: ReactNode }) {
  const { busy, run, wrong } = useAct();
  return <><div className="row">{before}<button type="button" disabled={busy} onClick={() => run(async () => { await desk.call(name, given); await again("Noted."); })}>{text}</button>{after}</div>{wrong}</>;
}

/** Where two documents do not agree and somebody asked, or a source with less weight was chosen */
function Unsure({ desk, r, again }: { desk: Desk; r: Extract<Look, { what: "clash" }>; again: Again }) {
  const topic = <To className="button" href={`/sources/review/${encodeURIComponent(r.topic)}`}>See its topic</To>;
  if (r.asks) return <li className="stack tight"><p className="note">{r.by} asks which one is right, {when(r.at)}.</p><Why b={r.because} /><Disagree desk={desk} k={r.full} done={() => again()} /><div className="row">{topic}</div></li>;
  return <Row name={r.title} tag="The source with less weight"><p>{r.by} chose it, {when(r.at)}. {r.says}</p>{r.document && <p>It is supported by <To href={`/sources/${r.document.id}`}>{r.document.name}</To>.</p>}<Why b={r.because} />
    <Done desk={desk} name="inbox_nothing" given={{ what: "clash", clash: r.clash }} text="I have seen it" again={again} before={topic} /></Row>;
}

/** Whoever writes does not know what an invented customer has to be told. The answer changes nothing by itself */
function Owner({ desk, r, again }: { desk: Desk; r: Extract<Look, { what: "customer" }>; again: Again }) {
  const [text, setText] = useState(""), { busy, run, wrong } = useAct(() => again());
  return <Row name={<To href={`/drafts/${r.draft}`}>{r.title}</To>} tag="An invented customer" tags={<span className="tag">Invented</span>}><p>{r.asks} <span className="note">{r.country}</span></p><p className="quote"><Words all={r.sentence} /></p><p className="note">That is what {r.sources.map(s => s.name).join(", ") || "the source"} says, and the assistant did not answer it with the draft of {r.by}. They ask you, {when(r.at)}{r.says ? `: “${r.says}”` : "."}</p>
    <Area label="What is right" value={text} set={setText} /><div className="row"><button type="button" disabled={busy} onClick={() => run(async () => { await desk.call("rehearsal_reply", { customer: r.customer, text }); await again("Sent. Whoever writes it decides."); })}>Send the answer</button></div>{wrong}</Row>;
}

/** What needs an answer: a change to write, or why there is nothing to change */
function Answer({ desk, r, again }: { desk: Desk; r: Answered; again: Again }) {
  const [open, setOpen] = useState(false), [why, setWhy] = useState(""), { busy, run, wrong } = useAct(() => again()), no = useRef<HTMLButtonElement>(null), after = useAfter(), finding = r.what === "finding", asks = r.what === "question", change = r.what === "change";
  const key = r.what === "finding" ? { what: "finding", finding: r.finding } : r.what === "change" ? { what: "change", draft: r.draft } : r.what === "question" ? { what: "question", question: r.question } : r.what === "lost" ? { what: "lost", lost: r.lost } : { what: "report", kind: r.kind, card: r.card, market: r.market, fault: r.fault };
  const name = r.what === "change" ? <To href={`/reviews/${r.draft}`}>{r.title}</To> : r.what === "question" ? <To href={`/words/text/${encodeURIComponent(r.text)}`}>{r.title}</To> : r.card && r.can_draft ? <To href={piece(r)} more={r.what === "report" ? { market: r.market } : {}}>{r.title}</To> : r.title;
  return <Row name={name} tag={finding ? "Finding" : change ? "Published change" : asks ? "Question" : r.what === "lost" ? "Without a proof" : "Report"} tags={r.what === "change" && <Risk level={r.risk} />}>
    {r.what === "finding" ? <><p>{r.by}, of independent control, {when(r.at)}:</p><p className="quote">{r.text}</p><p className="note">It changes nothing by itself. Say what follows from it.</p></>
      : r.what === "change" ? <><p>Already published with another person&apos;s signature, {when(r.at)}. You are told because {and(r.keys.map(k => AS[k]))}.</p><p className="note">“{r.reason}”</p></>
      : r.what === "question" ? <><p>{r.by}, who reviews {r.language}, does not understand the original: “{r.original}”</p><p className="quote">{r.note}</p></>
      : r.what === "lost" ? <><p className="quote">{r.text}</p><p>{r.why === "removed" ? `This sentence has lost its proof: “${r.document ?? "its document"}” does not say it any more` : `Without a source that rules: “${r.document ?? "its document"}” does not rule any more`}{r.country && `, in ${r.country}`}. It is still published.</p></>
      : <>{r.harm && <p className="wrong">It can do harm now, says whoever reported it.</p>}<p>{many(r.n, "report")}{!!r.care && `, ${r.care === r.n ? "all" : r.care} from human agents,`} {r.country ? `in ${r.country}` : "from somebody who did not say their country"}: “{r.says}”. The last one, {when(r.at)}.</p>
        {r.notes.map((t, n) => <p key={n} className="quote">{t}</p>)}{!!r.hidden && <p className="note">{many(r.hidden, "note")} in their own words, for whoever may read conversations.</p>}</>}
    <Why b={r.because} />
    <div className="row">
      {r.can_draft ? <button type="button" disabled={busy} onClick={() => run(async () => { const d = await desk.call<{ id: number; kind: string; card: string }>("inbox_draft", key); await desk.visit(`/drafts/${d.id}`, { kind: d.kind, card: d.card }); })}>Create a draft</button>
        : r.what === "question" ? <To className="button" href={`/words/text/${encodeURIComponent(r.text)}`}>Change the original</To> : !finding && !change && !r.card && <To className="button" href="/drafts/new">Write a new piece</To>}
      <button type="button" ref={no} disabled={busy} onClick={() => setOpen(true)}>{asks || finding ? "Answer it" : "Nothing to change"}</button></div>
    {open && <div className="stack boxed"><Area label={finding ? "What follows from it" : asks ? "What it means, for whoever reviews it" : "Why there is nothing to change"} value={why} set={setWhy} focus />
      <div className="row"><button type="button" disabled={busy} onClick={() => run(async () => { await desk.call("inbox_nothing", { ...key, reason: why }); await again("Noted, with your reason."); })}>{asks || finding ? "Send the answer" : "Nothing to change"}</button><button type="button" className="plain" onClick={() => { setOpen(false); after(() => no.current?.focus()); }}>Cancel</button></div></div>}
    {wrong}
  </Row>;
}
