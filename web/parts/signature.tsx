"use client";
// "Ask for a signature", in a draft: how risky the change is and why, who can sign it, what is left, and what became of the request.
import { type ReactNode, useEffect, useRef, useState } from "react";
import type { Desk } from "@/lib/desk";
import { when } from "@/lib/words";
import { type Level, Risk, useAfter, Wrong } from "./parts";
import { type Earlier, Joined, on, Raise, type Reason, Reasons, Rejected, type Signer, Signers, type Together } from "./signing";
import { To } from "./to";

type Last = { by: string; at: string; reason: string; stuck?: string; ended_by: string; ended_at: string; why: string };
type Asked = {
  state: string; on?: string; pieces: number; risk?: Level; why: Reason[]; raise: string[]; signers: Signer[]; last?: Last; hint?: { by: string; at: string; text: string }; together?: Together; withdraw?: boolean; reason: string; left: string[];
  covers?: boolean; unreviewed?: boolean; unproved?: { where: string; text: string }; again: Earlier[]; check?: boolean; ask?: boolean; originals: { id: number; title: string }[] };
type Page = {
  /** It changes each time that the draft does */ changed: unknown;
  /** Saves what is being typed, and says whether it could */ ready: () => Promise<boolean>;
  revision: () => number;
  /** The text of the button, if it is another one */ sends?: string;
  /** What to do once it is sent or withdrawn, instead of opening the draft again */ here?: () => Promise<unknown>;
  /** The invented customers ask first, and it is sent by itself at the end */ tries?: () => void;
  /** Opens the first text that the author has not opened */ first?: () => void };

export function Signature({ desk, id, changed, ready, revision, sends = "Ask for a signature", here, first, tries }: Page & { desk: Desk; id: number }) {
  const [d, setData] = useState<Asked | null>(null), [why, setWhy] = useState(""), [goes, setGoes] = useState<number | null>(null), [unopened, setUnopened] = useState<{ unopened: number; of: number } | null>(null), [busy, setBusy] = useState(false), [error, setError] = useState("");
  const turn = useRef(0), asked = useRef(false), box = useRef<HTMLElement>(null), after = useAfter();
  async function load() {
    const now = ++turn.current;
    try { const got = await desk.call<Asked>("draft_risk", { id }); if (now !== turn.current || !desk.alive()) return; setError(""); setData(got); setWhy(w => w || got.reason); } catch (e) { if (now === turn.current) setError((e as Error).message); }
  }
  useEffect(() => { const t = setTimeout(load, asked.current ? 700 : 0); asked.current = true; return () => clearTimeout(t); }, [changed]);      // a moment after the last change
  const left = async () => { if (here) { await here(); await load(); } else await desk.visit(`/drafts/${id}`); };
  async function act(work: () => Promise<unknown>) { setBusy(true); setError(""); try { await work(); } catch (e) { setError((e as Error).message); } finally { setBusy(false); } }
  /** The change of the original with which that of a country can be published. 0: they do not want to wait for it */
  const original = d?.originals.length ? goes === null || goes && !d.originals.some(x => x.id === goes) ? d.originals[0].id : goes : 0;
  async function send(anyway = false) {
    setBusy(true); setError("");
    try {
      if (!await ready()) return setError("First settle what is above: the last change is not saved.");
      const got = await desk.call<{ unopened?: number; of: number; tries?: boolean }>("draft_ask", { id, revision: revision(), reason: why, ...(original ? { with: original } : {}), ...(anyway ? { sure: true } : {}) });
      if (got.unopened) { desk.say(`You have not opened ${got.unopened} of ${got.of}.`); return setUnopened({ unopened: got.unopened, of: got.of }); }
      if (got.tries) { desk.say("The invented customers ask first. If all goes well, it is sent by itself."); setUnopened(null); await load(); return tries?.(); }
      desk.say("Sent. Customers do not get it until somebody signs."); setUnopened(null); await left();
    } catch (e) {
      setUnopened(null); await ((e as { field?: string }).field === "reason" ? after(() => box.current?.querySelector<HTMLElement>("#ask-why")?.focus()) : load()); setError((e as Error).message);
    } finally { setBusy(false); }
  }

  const waiting = (d: Asked, last: Last): ReactNode => <>
    <p>Sent by {last.by}, {when(last.at)}: “{last.reason}”</p>{last.stuck && <p className="notice bad">{last.stuck}</p>}
    <p>{d.state !== "scheduled" ? "It waits for:" : d.on ? `It is signed. It will be published on ${on(d.on)}, when the day begins.` : d.together ? "It is signed. It is published when the others are." : "It is signed. It will be published in a few minutes."}</p><Signers all={d.signers} /><Joined t={d.together} />
    {d.together?.alone && <button type="button" disabled={busy} onClick={() => act(async () => { await desk.call("draft_alone", { id }); desk.say("Published. The countries that were not signed go on by themselves."); await left(); })}>Publish it without them</button>}
    <div className="row"><To className="button" href={`/reviews/${id}`}>{d.state === "scheduled" ? "See what was signed" : "See it as whoever signs"}</To>
      {d.withdraw && <button type="button" disabled={busy} onClick={() => act(async () => { await desk.call("draft_withdraw", { id }); desk.say("Withdrawn. You can go on writing."); await left(); })}>{d.state === "scheduled" ? "Withdraw it" : "Withdraw the request"}</button>}</div></>;
  const sending = (d: Asked): ReactNode => { const n = d.signers.length; return <>
    {d.on && <p className="notice">It is for {on(d.on)}. It can be signed now, and it is published when that day begins.</p>}
    {!!n && <><p>{d.on ? `${n === 1 ? "One person has" : `${n} different people have`} to sign it:` : n === 1 ? "One signature publishes it. Any of them can give it:" : `${n} different people have to sign it. It is published with the last signature:`}</p><Signers all={d.signers} /></>}
    {d.covers && <p className="note">Nobody reviews the countries in this company, so the owner of the department covers them.</p>}
    {d.unreviewed && <p className="notice">Nobody who reviews this language has written it or can sign it. It will be marked “Not reviewed by a native speaker”.</p>}
    {d.unproved && <p className="notice">It is high risk and {d.unproved.where} has no source: “{d.unproved.text}” Whoever signs has to say what proves it, and without a source they cannot approve it. Add one in the piece.</p>}
    <Rejected all={d.again} />
    {!!d.left.length && <div className="notice"><div className="stack"><p>Before it can be sent:</p><ul>{d.left.slice(0, 8).map(x => <li key={x}>{x}</li>)}{d.left.length > 8 && <li>And {d.left.length - 8} more</li>}</ul></div></div>}
    {d.check && <div className="row"><To className="button" href={`/drafts/${id}/check`}>The full check</To><span className="note">All the tests, with the draft and with what customers use.</span></div>}
    {!d.ask ? <p className="note">Only somebody who has written this draft can ask for its signature.</p> : <>
      <label className="field">Why you make this change<textarea id="ask-why" rows={3} maxLength={2000} value={why} onChange={e => setWhy(e.target.value)} /><small>Whoever signs reads it, and it stays in the history.</small></label>
      {!!d.originals.length && <div className="stack tight"><label className="check"><input type="checkbox" id="ask-with" checked={!!original} onChange={e => setGoes(e.target.checked ? d.originals[0].id : 0)} />Publish with the original</label>
        <p className="note">The original is going to change too: <To href={`/reviews/${d.originals[0].id}`}>{d.originals[0].title}</To>. Each one needs its own signature, and customers get both at once. If the original is not published, this one comes back to you.</p></div>}
      <div className="row"><button type="button" className="main" id="ask-go" disabled={busy || !!d.left.length || !!unopened} onClick={() => send()}>{sends}</button></div>
      <div>{unopened && <div className="notice"><div className="stack"><p>You have not opened {unopened.unopened} of {unopened.of}. The AI wrote them, and nobody would have read them before they are sent.</p>
        <div className="row"><button type="button" autoFocus disabled={busy} onClick={() => send(true)}>Send them anyway</button><button type="button" onClick={() => { setUnopened(null); first?.(); }}>Open them first</button></div></div></div>}</div>
      <p className="note">Somebody else signs, with the before and after in front of them.</p></>}</>; };

  return <section className="panel improve" id="signature" tabIndex={-1} ref={box}><h2>Ask for a signature</h2>
    <div className="stack">{d && <>
      {d.hint ? <div className="notice"><p>Sent back by {d.hint.by}, {when(d.hint.at)}, because a reserved question gets worse: “{d.hint.text}”</p><To className="button" href={`/drafts/${id}/check`}>See the full check</To></div>
        : d.last && ["returned", "rejected"].includes(d.state) && <div className="notice"><p>{d.state === "returned" ? "Sent back" : "Rejected"} by {d.last.ended_by}, {when(d.last.ended_at)}: “{d.last.why}”</p></div>}
      {!d.pieces ? <p>Change something first.</p> : d.risk && <><div className="row"><Risk level={d.risk} /></div><Reasons why={d.why} several={d.pieces > 1} />{!!d.raise.length && <Raise key={d.raise.join()} desk={desk} id={id} levels={d.raise} done={load} />}</>}
      {["in_review", "scheduled"].includes(d.state) ? waiting(d, d.last!) : d.state === "published" ? <div className="row"><span className="tag good">Published</span><To className="button" href={`/reviews/${id}`}>See what was signed</To></div> : !!d.pieces && ["open", "returned"].includes(d.state) && sending(d)}</>}</div>
    <Wrong>{error}</Wrong></section>;
}

/** Goes to one of the panels at the bottom of a draft */
export function jump(id: string) { const x = document.getElementById(id); x?.focus({ preventScroll: true }); x?.scrollIntoView({ block: "start" }); }
