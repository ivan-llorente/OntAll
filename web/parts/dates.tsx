"use client";
// Before which day a piece has to be reviewed. The same parts in the page of the piece, in the inbox and in the list of what has no date.
// "Still correct" keeps the text and gives it another date: it publishes nothing.
import { type ReactNode, useRef, useState } from "react";
import type { Desk } from "@/lib/desk";
import { many, or } from "@/lib/words";
import { Area, type Source, useAct, useAfter } from "./parts";

export type Place = {
  kind: string; card: string; market: string | null; name?: string; title: string; version: number; topic?: string; review_by?: string; proposed: string; passed?: boolean; left: number; stops?: boolean; stopped?: boolean;
  by?: string; checked_against?: string; can: boolean; who: string[]; says: { name: string; text: string }[]; sources?: Source[] };
/** What is known of the dates of the other articles of each topic, and the first day that can be chosen */
export type About = { topics: Record<string, { name: string; days: Record<string, number> }>; most: number; first: string };
export type Dated = About & { topic?: string; places: Omit<Place, "kind" | "card">[] };

export const day = (iso: string) => new Date(iso).toLocaleDateString("en-GB", { day: "numeric", month: "long", year: "numeric", timeZone: "UTC" });
export const path = (p: { kind: string; card: string }) => `/content/${p.kind}/${encodeURIComponent(p.card)}`;
export const named = (p: Place) => p.name ? `“${p.title}” in ${p.name}` : p.title;
// A policy goes on being checked by the code: what expires is the message that a customer hears
export const HELD = "Its condition is still checked, but the chat no longer gives its message: it says that it cannot confirm it now, and passes the customer to a person.";
/** Why there is no button "Still correct" */
export const cannot = (p: { who: string[] }) => p.who.length ? `${or(p.who)} can say that it is still correct.` : "Nobody else can say that it is still correct. Change it, or ask the access administrator for another person.";

/** What a version says of its review, in each country */
export const InVersion = ({ all }: { all: { country?: string; review_by: string; by: string; checked_against?: string }[] }) => <>{all.map((r, n) => <p key={n} className="note">{r.country && `In ${r.country}: `}Review before {day(r.review_by)}, says {r.by}.{r.checked_against && ` Still correct, checked against: ${r.checked_against}`}</p>)}</>;

/** "Review before 23 June 2027", or what has passed */
export function Before({ p }: { p: Pick<Place, "kind" | "review_by" | "passed" | "left" | "stops"> }) {
  if (!p.review_by) return <span className="note">Without a review date</span>;
  if (!p.passed) return <span className={p.left < 30 ? "tag wait" : undefined}>Review before {day(p.review_by)}</span>;
  return <><span className="tag bad">Overdue</span><span>It had to be reviewed before {day(p.review_by)}. {!p.stops ? "The chat goes on using it." : p.kind === "policy" ? HELD : "The chat does not use it: it says that it cannot confirm it now, and passes the customer to a person."}</span></>;
}

/** What many articles of a topic that expire on the same day will mean. It warns, and stops nobody */
export function Crowded({ chosen, topics, most }: { chosen: { topic?: string; card: string; day: string }[] } & Pick<About, "topics" | "most">) {
  const found = new Map<string, Set<string>>();
  for (const x of chosen) if (x.topic && x.day) { const k = JSON.stringify([x.topic, x.day]); found.set(k, (found.get(k) ?? new Set()).add(x.card)); }
  const all = [...found].map(([k, cards]) => { const [topic, on] = JSON.parse(k), about = topics[topic]; return { k, name: about?.name ?? topic, on, n: cards.size + (about?.days[on] ?? 0) }; }).filter(x => x.n > most);
  return <div className="stack" aria-live="polite">{all.map(x => <p key={x.k} className="notice">{many(x.n, "article")} of “{x.name}” would have to be reviewed before the same day, {day(x.on)}. If nobody does it in time, they all expire at once. Think of different days.</p>)}</div>;
}

/** The first day that can be chosen is the one after `first` */
export const following = (first: string) => { const d = new Date(first); d.setUTCDate(d.getUTCDate() + 1); return d.toISOString().slice(0, 10); };

/** The form of "Still correct" for one or several places. `done`: what the page does once it is noted, or if somebody else had changed it */
export function StillCorrect({ desk, places, about, done, cancel }: { desk: Desk; places: Place[]; about: About; done: () => Promise<unknown>; cancel: () => void }) {
  const [on, setOn] = useState(places.map(p => p.proposed).sort()[0] ?? ""), [what, setWhat] = useState(""), form = useRef<HTMLFormElement>(null), { busy, run, wrong } = useAct(done), after = useAfter();
  const send = () => run(async () => {
    let got: { review_by: string };
    try { got = await desk.call("expiry_keep", { pieces: places.map(({ kind, card, market, version }) => ({ kind, card, market, version })), review_by: on, checked_against: what }); }
    catch (e) { if ((e as { status?: number }).status !== 409) after(() => form.current?.querySelector<HTMLElement>((e as { field?: string }).field === "review_by" ? "input" : "textarea")?.focus()); throw e; }
    if (!desk.alive()) return;
    await done(); desk.say(`Noted. The next review is before ${day(got.review_by)}.`);
  });
  return <form className="boxed stack still" ref={form} onKeyDown={e => { if (e.key === "Escape") cancel(); }} onSubmit={e => { e.preventDefault(); send(); }}>
    <p>The text stays as it is. Nothing is published.</p>
    <Area label="What you have checked it against" help="A document, an address, a person. It stays in the history." max={500} value={what} set={setWhat} focus />
    <label className="field narrow">Review it again before<input type="date" min={following(about.first)} value={on} onChange={e => setOn(e.target.value)} /></label>
    <Crowded chosen={places.map(p => ({ ...p, day: on }))} topics={about.topics} most={about.most} />
    <div className="row"><button className="main" disabled={busy}>{places.length > 1 ? `The ${places.length} are still correct` : "It is still correct"}</button><button type="button" className="plain" onClick={cancel}>Cancel</button></div>{wrong}
  </form>;
}

/** The dates of a piece. The page does not fail if this does */
export const dates = (desk: Desk, kind: string, card: string): Promise<Dated | string> => desk.call<Dated>("expiry_get", { kind, card }).catch(e => (e as Error).message);

/** The dates of a piece, with "Still correct" for whoever may say it. `first`: what `dates` brought. `then`: what the page does once it is noted, if more than the dates may have changed */
export function Dates({ desk, kind, card, first, then }: { desk: Desk; kind: string; card: string; first: Dated | string; then?: () => Promise<unknown> }) {
  const [data, setData] = useState(first), [open, setOpen] = useState<number | null>(null), box = useRef<HTMLDivElement>(null), after = useAfter();
  const again = async () => { const got = await dates(desk, kind, card); if (desk.alive()) { setData(got); setOpen(null); after(() => box.current?.querySelector("button")?.focus({ preventScroll: true })); } };
  if (typeof data === "string") return <div className="stack"><p className="notice">Its review date could not be read. {data}</p><button type="button" onClick={again}>Try again</button></div>;
  const one = (p: Dated["places"][number], n: number): ReactNode => {
    const place = { ...p, kind, card, topic: data.topic };
    return <div key={p.market ?? ""} className="stack tight">
      <p className="row">{(p.name || data.places.length > 1) && <b>{p.name ?? "The common text"}</b>}<Before p={place} /></p>
      {p.checked_against ? <p className="note">{p.by} said that it was correct. Checked against: {p.checked_against}</p> : p.by && <p className="note">The date of {p.by}, who signed it.</p>}
      <div className="stack tight" data-place={n}>{open === n ? <StillCorrect desk={desk} places={[place]} about={data} done={then ?? again} cancel={() => { setOpen(null); after(() => box.current?.querySelector<HTMLElement>(`[data-place="${n}"] button`)?.focus()); }} />
        : p.can && <div className="row"><button type="button" onClick={() => setOpen(n)}>{p.review_by ? "Still correct" : "Give it a date"}</button></div>}</div>
      {!p.can && p.passed && <p className="note">{cannot(p)}</p>}
    </div>;
  };
  return <div className="stack" ref={box}>{data.places.map(one)}</div>;
}

/** The dates of a piece in a panel of their own, or nothing if it has no places */
export const NextReview = (given: Parameters<typeof Dates>[0]) => typeof given.first !== "string" && !given.first.places.length ? null : <section className="panel"><h2>Next review</h2><Dates {...given} /></section>;
