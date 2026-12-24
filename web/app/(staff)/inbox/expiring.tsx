"use client";
// What has to be reviewed soon: a row for each piece, and the notice of some that expire on the same day.
import { useRef, useState } from "react";
import type { Desk } from "@/lib/desk";
import { many, sort } from "@/lib/words";
import { type About, cannot, day, HELD, named, path, type Place, StillCorrect } from "@/parts/dates";
import { Fold, OpenDraft, Origin, useAct, useAfter } from "@/parts/parts";
import { To } from "@/parts/to";

export type Expires = Place & { review_by: string; change?: boolean; asked?: number };
export type Notice = { what: "expires"; review_by: string; left: number; notices: number[]; stops: number; pieces: { kind: string; card: string; name: string }[] };
const RULES = ["policy", "action"];
const ago = (n: number) => n === 1 ? "tomorrow" : n > 1 ? `in ${many(n, "day")}` : !n ? "today" : `${many(-n, "day")} ago`;
const stops = (p: { kind: string }) => p.kind === "policy" ? "the chat stops giving its message, and passes the customer to a person" : "the chat stops using it";

export function Expiring({ desk, p, about, again }: { desk: Desk; p: Expires; about: About; again: () => Promise<void> }) {
  const [open, setOpen] = useState(false), act = useAct(), keep = useRef<HTMLButtonElement>(null), after = useAfter();
  return <li className="stack tight">
    <div className="row found"><h3><To href={path(p)}>{named(p)}</To></h3><span className={p.passed ? "tag bad" : "tag wait"}>{p.stopped && p.kind !== "policy" ? "The chat does not use it" : p.passed ? "Overdue" : `Expires ${ago(p.left)}`}</span></div>
    <p>{p.passed ? `It had to be reviewed before ${day(p.review_by)}.${!p.stopped ? " The chat goes on using it." : p.kind === "policy" ? ` ${HELD}` : " Customers who ask about it are passed to a person."}` : `Review before ${day(p.review_by)}.${p.stops ? ` If nobody does, that day ${stops(p)}.` : ""}`}</p>
    <p className="note">{sort(p.kind)}. {p.asked ? `${many(p.asked, "customer")} asked about it in the last 30 days.` : "No customer has asked about it in the last 30 days."}{p.checked_against && ` Last time it was checked against: ${p.checked_against}`}</p>
    <Fold title="What it says">{p.says.map((x, n) => <div key={n} className="stack tight">{p.says.length > 1 && <h4>{x.name}</h4>}<p className="quote">{x.text}</p></div>)}<div className="note">Source: <Origin sources={p.sources} /></div></Fold>
    {!p.can && <p className="note">{cannot(p)}</p>}
    {!open && <div className="row">{p.can && <button type="button" ref={keep} onClick={() => setOpen(true)}>Still correct</button>}
      {RULES.includes(p.kind) ? <To className="button" href={`/policies/${p.kind === "action" ? "actions/" : ""}${encodeURIComponent(p.card)}`} more={{ market: p.market }}>Open its editor</To> : p.change && <OpenDraft desk={desk} act={act} piece={{ kind: p.kind, id: p.card }}>Change it</OpenDraft>}</div>}
    <div>{open && <StillCorrect desk={desk} places={[p]} about={about} done={again} cancel={() => { setOpen(false); after(() => keep.current?.focus()); }} />}</div>
    {act.wrong}
  </li>;
}

/** Some pieces that expire on the same day */
export function Together({ desk, r, again }: { desk: Desk; r: Notice; again: (said: string) => Promise<void> }) {
  const { busy, run, wrong } = useAct(), n = r.pieces.length, links = (all: Notice["pieces"]) => <ul className="links">{all.map(p => <li key={`${p.kind} ${p.card} ${p.name}`}><To href={path(p)}>{p.name}</To></li>)}</ul>;
  return <li className="stack tight">
    <div className="row found"><h3>{many(n, "piece")} to review before {day(r.review_by)}</h3><span className="tag wait">Expires {ago(r.left)}</span></div>
    {!!r.stops && <p>If nobody reviews {n === 1 ? "it" : "them"}, that day {n === 1 ? stops(r.pieces[0]) : `the chat stops using ${r.stops === n ? "them" : `${r.stops} of them`}`}.</p>}
    {n > 5 ? <>{links(r.pieces.slice(0, 5))}<Fold title={`${n - 5} more`}>{links(r.pieces.slice(5))}</Fold></> : links(r.pieces)}
    <div className="row"><To className="button" href="/inbox" more={{ tab: "expiring" }}>See what expires soon</To><button type="button" disabled={busy} onClick={() => run(async () => { await desk.call("expiry_seen", { notices: r.notices }); await again("Noted."); })}>I have seen it</button></div>{wrong}
  </li>;
}
