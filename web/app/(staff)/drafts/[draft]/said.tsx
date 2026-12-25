"use client";
// What a draft says above the piece: what could not be saved, whose it is, and what has to be chosen when two people wrote the same.
import { Fragment, type ReactNode, useEffect, useRef, useState } from "react";
import type { Desk } from "@/lib/desk";
import { and } from "@/lib/words";
import { Fold, Marked } from "@/parts/parts";
import { To } from "@/parts/to";
import { clock, type Piece } from "../shared";
import type { Clash, Writing } from "./writing";

/** A panel that has to be answered: the keyboard goes to it when it appears */
function Asks({ cls, title, children, say }: { cls?: string; title: string; children: ReactNode; say: Desk["say"] }) {
  const box = useRef<HTMLElement>(null);
  useEffect(() => { box.current?.focus(); box.current?.scrollIntoView({ block: "center" }); say(title); }, []);
  return <section ref={box} tabIndex={-1} className={`boxed stack ${cls ?? ""}`}><h2>{title}</h2>{children}</section>;
}

export function Said({ w, desk, apart }: { w: Writing; desk: Desk; apart?: ReactNode }) {
  const { draft, piece } = w.data;
  if (w.clash) return <Two key={w.clash.now.revision} w={w} desk={desk} clash={w.clash} />;
  if (w.refers && piece) return <Asks title="Something needs it" say={desk.say}>
    {!!w.refers.refers.length && <><p>These pieces name it, and would be left without it:</p><ul>{w.refers.refers.map(r => <li key={`${r.kind} ${r.id}`}><Link w={w} p={r} /></li>)}{!!w.refers.more && <li>And {w.refers.more} more</li>}</ul></>}
    {!!w.refers.questions.length && <><p>These test questions expect it, and would fail:</p><ul>{w.refers.questions.map(q => <li key={q}>{q}</li>)}</ul></>}
    <div className="row"><button type="button" className="danger" onClick={() => w.act("remove", { kind: piece.kind, card: piece.id, sure: true })}>Remove it anyway</button><button type="button" onClick={() => w.tell()}>Keep it</button></div></Asks>;
  return <>
    {w.error && <div className="notice bad"><p>{w.error}</p>{w.retry && w.waiting() && <button type="button" onClick={() => w.again()}>Try again</button>}</div>}
    {apart}
    {draft.conversation && <p className="note">It began in <To href={`/conversations/${draft.conversation}`}>conversation {draft.conversation}</To>.</p>}
    {draft.signal && <div className="stack tight"><p className="note">It began in what is seen in the conversations{draft.signal.invented && ", which are invented"}. <To href={`/quality/${draft.signal.id}`}>See them</To></p>
      {!!draft.signal.phrases.length && <Fold open title={`What customers wrote (${draft.signal.phrases.length})`}><ul>{draft.signal.phrases.map((p, n) => <li key={n} lang={p.language}>“{p.text}”</li>)}</ul><p className="note">These phrases are asked when the draft is tested, to see whether the assistant finds the article.</p></Fold>}</div>}
    {draft.goes_back && <><p className="notice">{draft.goes_back.says}</p>{draft.goes_back.wrong && <p className="notice bad">{draft.goes_back.wrong}</p>}</>}
    {draft.says ? <div className="notice"><p>{draft.state === "in_review" ? "This draft is waiting for a signature." : draft.says}</p>{draft.state === "in_review" && <To className="button" href={`/reviews/${w.id}`}>See it as whoever signs</To>}</div>
      : draft.waits ? <p className="notice">This draft is waiting for a signature. If you change something, the request is withdrawn{draft.authors.includes(desk.me!.name) ? "." : ", you become an author and somebody else signs."}</p>
      : piece && piece.state !== "removed" && !piece.can.common && <p className="notice">{piece.can.markets.length && piece.kind !== "topic" ? `You can only change what is said in ${and(piece.can.markets.map(m => w.data.markets[m]))}. The rest is for reading.` : "You can read this draft, but not change this piece."}</p>}
    {w.shown().map(p => <Fragment key={p.kind}>{p.others.map(o => <p key={o.id} className="notice"><span>{p !== piece && `Topic «${p.name}». `}{o.text} </span><To href={`/drafts/${o.id}`} more={{ kind: p.kind, card: p.id }}>See it</To></p>)}{p.moved && <Moved w={w} p={p} moved={p.moved} />}</Fragment>)}
  </>;
}

/** A link to another piece of the same draft */
export const Link = ({ w, p, now, children }: { w: Writing; p: { kind: string; id: string; name: string }; now?: boolean; children?: ReactNode }) => <To href={`/drafts/${w.id}`} more={{ kind: p.kind, card: p.id, edit: w.edit && w.data.draft.waits ? 1 : "" }} aria-current={now || undefined}>{children ?? p.name}</To>;

function Moved({ w, p, moved }: { w: Writing; p: Piece; moved: NonNullable<Piece["moved"]> }) {
  const keep = (keep: string) => w.act("settle", { kind: p.kind, card: p.id, keep });
  return <section className="boxed stack"><h2>The published version has changed since you began</h2><p>{moved.gone ? `“${p.name}” is not published any more.` : `“${p.name}”. Nobody can sign it until you choose.`}</p>
    {moved.differences.map(d => <div key={d.name}><h3>{d.name}</h3><div className="versus three">{([["When you began", d.began], ["Published now", d.published], ["Yours", d.yours]] as const).map(([name, text]) => <div key={name}><h4>{name}</h4><Marked all={[text]} tag="mark" /></div>)}</div></div>)}
    {!w.data.draft.says && <div className="row"><button type="button" className="main" onClick={() => keep("mine")}>Keep my changes on top of it</button><button type="button" onClick={() => keep("published")}>Leave the published one</button></div>}</section>;
}

/** Two people wrote the same piece: both texts, and one to choose for each part */
function Two({ w, desk, clash: { now } }: { w: Writing; desk: Desk; clash: Clash }) {
  const [mine, setMine] = useState(() => now.differences.map(d => d.field).filter(f => w.mine(f))), me = now.by === desk.me!.id, who = me ? "You" : now.name || "Somebody";
  return <Asks cls="clash" title={`${who} changed this draft ${me ? "in another window " : ""}at ${clock(now.at)}`} say={desk.say}><p>Your text is not lost. Choose which one stays in each part.</p>
    {now.differences.map((d, n) => { const option = (text: string, value: boolean, body: string[]) => <div><label className="check"><input type="radio" name={`clash-${n}`} checked={mine.includes(d.field) === value} onChange={() => setMine(value ? [...mine, d.field] : mine.filter(f => f !== d.field))} />{text}</label><Marked all={body} tag="mark" /></div>;
      return <fieldset key={d.field}><legend>{d.name}</legend><div className="versus">{option(me ? "The other window's" : `${who}'s`, false, d.theirs)}{option("Yours", true, d.yours)}</div></fieldset>; })}
    <button type="button" className="main" onClick={() => w.settle(mine)}>Save what I have chosen</button></Asks>;
}
