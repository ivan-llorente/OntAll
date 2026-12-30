"use client";
// The review of a proposal, /reviews/<draft>: what changes, what proves it, what the chat would answer, whom it affects and, after all that, the decision.
// The AI gives no opinion here, and the four ways to decide weigh the same.
import { useRef, useState } from "react";
import { Screen, useRest } from "@/frame/screen";
import type { Desk, Refused } from "@/lib/desk";
import { and, many, when } from "@/lib/words";
import { Answers } from "@/parts/disagree";
import { Asked } from "@/parts/invented";
import { Crumbs, Risk, useAfter } from "@/parts/parts";
import { Joined, on, Raise, Reasons, Rejected, Signers } from "@/parts/signing";
import { Stopped } from "@/parts/stopping";
import { To } from "@/parts/to";
import { Afterwards, Decision, type How, type Note } from "./decision";
import { Changes, Checked, Proofs, Simulated, Whom } from "./proposed";
import { Allowed } from "./rules";
import { ENDED, mark, type Review, STATE } from "./shared";

const FROM: Record<string, string> = { ai: "Written by the AI from documents", failure: "It came from a test that failed", report: "It came from a report", version: "It came from an earlier version" };
const called = (data: Review, v: Review["versions"][number]) => data.pieces.find(p => p.kind === v.kind && p.id === v.id)?.name;
/** "It is version 5.", or that of each piece */
function numbered(data: Review) {
  const all = data.versions; if (all.length === 1) return `It is version ${all[0].version}.`;
  return all.length ? `It is ${and(all.slice(0, 3).map(v => `version ${v.version} of “${called(data, v) ?? v.name ?? v.id}”`))}${all.length > 3 ? `, and ${all.length - 3} more` : ""}.` : "";
}

export default function Reviews() {
  const [id] = useRest();
  return <Screen name="reviews" exact={false} load={async desk => { if (!id) { await desk.visit("/inbox"); return null; } return desk.call<Review>("review_get", { draft: Number(id) }); }}>{(desk, first) => first && <One desk={desk} id={Number(id)} first={first} />}</Screen>;
}

function One({ desk, id, first }: { desk: Desk; id: number; first: Review }) {
  const [data, setData] = useState(first), [news, setNews] = useState(""), [clash, setClash] = useState(""), [before, setBefore] = useState<Set<string> | null>(null), [note, setNote] = useState<Note>({ how: null, text: "" }), [next, setNext] = useState<{ id: number } | null>(null), [looking, setLooking] = useState(false), [agrees, setAgrees] = useState<number | null>(null);
  const top = useRef<HTMLDivElement>(null), after = useAfter(), { draft: d, request } = data, get = () => desk.call<Review>("review_get", { draft: id }), again = async () => { const got = await get(); if (desk.alive()) setData(got); };

  async function decide(decision: How, given: object) {
    try {
      const got = await desk.call<Review>("review_decide", { draft: id, revision: d.revision, decision, ...given }), more = (await desk.call<{ sign: { id: number }[] }>("inbox_list").catch(() => ({ sign: [] }))).sign[0] ?? null;
      if (!desk.alive()) return;
      const says = decision === "send_back" ? `Sent back: ${note.text}` : decision === "reject" ? "Rejected." : got.release ? `Published. ${numbered(got)}${got.told.length ? ` ${and(got.told)} ${got.told.length === 1 ? "has" : "have"} been told.` : ""}` : `Signed by you. ${many(got.signers.filter(s => !s.signed).length, "more signature")} missing. It does not reach customers yet.`;
      setData(got); setNews(says); setClash(""); setBefore(null); setNote({ how: null, text: "" }); setNext(more); desk.say(says);
      after(() => { scrollTo(0, 0); (top.current?.querySelector<HTMLElement>("a, button") ?? document.getElementById("f-main"))?.focus({ preventScroll: true }); });
    } catch (e) {
      const x = e as Refused; if (x.status !== 409) throw x;
      const fresh = await get().catch(() => { throw x; });      // what is on the page is still there, with the error
      if (!desk.alive()) return;
      setBefore(fresh.draft.revision !== d.revision ? new Set(data.pieces.flatMap(p => p.changes.flatMap(c => c.after.map(l => mark(p, c.field, l))))) : null);
      setData(fresh); setClash(x.message); desk.say(x.message); after(() => scrollTo(0, 0));
    }
  }
  async function looked() { setLooking(true); try { await desk.call("review_seen", { draft: id }); await again(); desk.say("Noted."); } catch (e) { desk.say((e as Error).message); } finally { setLooking(false); } }

  return <>
    <div><Crumbs><To href="/inbox">Inbox</To></Crumbs><div className="head"><div><h1>{d.title}</h1><p className="row"><span className={STATE[d.state][1]}>{STATE[d.state][0]}</span><span className="note">Draft, revision {d.revision}. Proposed by {and(d.authors) || "the AI"}.{d.origin && FROM[d.origin] && ` ${FROM[d.origin]}.`}</span></p></div><To className="button" href={`/drafts/${id}`}>Open the draft</To></div></div>
    <div className="stack" ref={top}>
      {news && <div className="notice good"><p>{news}</p>{next ? <To className="button" href={`/reviews/${next.id}`}>Review the next one</To> : <To className="button" href="/inbox">Nothing else waits for you. Back to the inbox</To>}</div>}
      {clash && <div className="notice bad"><p>{clash}</p></div>}
      {clash && !data.can && note.text && <div className="stack boxed"><h4>Your notes</h4><p className="said-text">{note.text}</p></div>}
      {request.stuck && d.state === "in_review" && <p className="notice bad">{request.stuck}</p>}
      {data.look && <div className="notice"><p>It was published with another person&apos;s signature, and it is yours too. If something is wrong, open the piece and propose another change.</p><button type="button" disabled={looking} onClick={looked}>I have looked at it</button></div>}
      {d.state === "scheduled" && <p className="notice good">{d.on ? `It is signed. It will be published on ${on(d.on)}, when the day begins, if everything still fits.` : "It is signed. It waits for the change that it is published with."}</p>}
      {d.together && <div className="notice"><Joined t={d.together} /></div>}
      {d.state === "returned" && request.stuck && <p className="notice bad">{d.on && "It was not published on its day. "}{request.stuck}</p>}
      {["open", "discarded"].includes(d.state) && <p className="notice">{request.says ?? "It was changed."} It is not what somebody was asked to sign any more.{d.state === "open" && " It comes back to the inbox when somebody asks for a signature again."}</p>}
      {data.unreviewed && <p className="notice">Nobody who reviews this language has written it or can sign it. If it is published, it is marked “Not reviewed by a native speaker”.</p>}
      {data.author && d.state === "in_review" && <p className="notice">You have edited this draft, so somebody else signs it.</p>}
      {data.stops.map(s => <Stopped key={s.id} s={s} far />)}
      <Rejected all={data.again} />
    </div>
    <div className="stack wide">
      <section className="panel"><div className="row"><Risk level={data.risk} /><span className="note">Asked by {request.by}, {when(request.at)}</span></div><Reasons why={data.why} several={data.pieces.length > 1} /><p className="quote">{request.reason}</p>{!!data.raise.length && <Raise key={data.raise.join()} desk={desk} id={id} levels={data.raise} done={again} />}</section>
      <Changes data={data} before={before} />{data.disagreed && <Answers d={data.disagreed} />}
      {data.rules && <Allowed x={data.rules} draft={id} classify={async answers => { const got = await desk.call<Review>("review_classify", { draft: id, answers }); if (desk.alive()) { setData(got); desk.say("Saved. Now you see what the author said."); } }} />}
      <Proofs pieces={data.pieces} /><Asked t={data.customers} agrees={agrees === d.revision} agree={data.can ? yes => setAgrees(yes ? d.revision : null) : undefined} /><Simulated t={data.test} draft={id} /><Checked c={data.check} /><Whom pieces={data.pieces} />
      {data.can ? <><Decision desk={desk} id={id} data={data} note={note} setNote={setNote} sent={decide} read={agrees === d.revision} /><Afterwards data={data} /></> : <Decided data={data} />}
    </div>
  </>;
}

const Decided = ({ data }: { data: Review }) => <section className="panel"><h2>Signatures</h2>
  {!!data.versions.length && <><p>{numbered(data)}</p><ul className="links">{data.versions.map(v => <li key={`${v.kind} ${v.id}`}><To href={`/versions/${v.kind}/${encodeURIComponent(v.id)}`}>Versions of {v.name ?? called(data, v) ?? v.id}</To></li>)}</ul></>}
  {data.draft.state === "in_review" && <><p>It waits for:</p><Signers all={data.signers} /></>}
  {!!data.decided.length && <ul className="rows">{data.decided.map((s, n) => <li key={n} className="stack tight"><div className="row"><span>{ENDED[s.decision]} by {s.by}</span>{s.reason && <span>“{s.reason}”</span>}<span className="note push">{when(s.at)}</span></div>
    {s.evidence && <p className="note">What proves “{s.evidence.text}”: {s.evidence.answer ? s.evidence.answer.where : "nothing sufficient"}.</p>}</li>)}</ul>}
  {!!data.told.length && <p className="note">{and(data.told)} {data.told.length === 1 ? "was" : "were"} told.</p>}</section>;
