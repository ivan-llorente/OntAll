"use client";
// The decision, after everything else: approve, edit, send back or reject. The four weigh the same. Before it, what proves a new figure, whether a stop is solved and when each piece has to be looked at again.
import { useRef, useState } from "react";
import type { Desk, Refused } from "@/lib/desk";
import { or } from "@/lib/words";
import { Crowded, day, following } from "@/parts/dates";
import { useAfter, Wrong } from "@/parts/parts";
import { on, Signers } from "@/parts/signing";
import { Solves } from "@/parts/stopping";
import type { Dates, ENDED, Proof, Review } from "./shared";

export type How = keyof typeof ENDED;
export type Note = { how: "send_back" | "reject" | null; text: string };
const NOTHING = "nothing";
const about = (q?: Proof) => q && JSON.stringify([q.kind, q.card, q.field, q.text, q.sources]);

/** `sent`: what the page does with a decision. It throws what has to be read beside the button */
export function Decision({ desk, id, data, note, setNote, sent, read }: { desk: Desk; id: number; data: Review; note: Note; /** What the author set aside of the invented customers */ read: boolean; setNote: (note: Note) => void; sent: (how: How, given: object) => Promise<void> }) {
  const [proof, setProof] = useState<{ of?: string; value: string } | null>(null), [solved, setSolved] = useState<Record<number, boolean>>({}), [days, setDays] = useState<Record<string, string>>({}), [agrees, setAgrees] = useState(""), [busy, setBusy] = useState(false), [wrong, setWrong] = useState("");
  const from = useRef<HTMLElement | null>(null), why = useRef<HTMLTextAreaElement>(null), after = useAfter(), q = data.question, answer = q && proof?.of === about(q) ? proof!.value : null;      // what was said of another sentence does not count
  const places = (data.review?.pieces ?? []).flatMap(p => p.places.map(x => ({ p, x, key: `${p.kind}/${p.card}/${x.market}`, day: days[`${p.kind}/${p.card}/${x.market}`] ?? x.proposed ?? "" })));
  const both = (data.disagreed?.answers ?? []).filter(x => x.answer === "right"), said = both.map(x => `${x.card} ${x.other} ${x.reason} ${x.at}`).join(), unread = !!both.length && agrees !== said;      // what they agreed with before it changed does not count
  const lacks = !!q && answer === null, off = busy || lacks, asks = data.stops.some(s => s.asks), aside = !!data.customers?.aside && !read, nope = !!q && answer === NOTHING, unsaid = data.stops.some(s => s.asks && solved[s.id] === undefined) || places.some(x => x.x.needed && !x.day);
  async function go(how: How) {
    const reason = how === "approve" ? "" : note.text, review_by: Record<string, Record<string, string>> = {};
    for (const { p, x, day } of places) if (day) (review_by[`${p.kind}/${p.card}`] ??= {})[x.market] = day;
    setBusy(true); setWrong("");
    try { await sent(how, { ...(reason ? { reason } : {}), ...(q ? { evidence: nope ? NOTHING : Number(answer) } : {}), ...(how === "approve" ? { ...(data.stops.length ? { solves: solved } : {}), ...(read ? { customers: true } : {}), ...(both.length ? { agrees: !unread } : {}), review_by } : {}) }); } catch (e) { setWrong((e as Refused).message); } finally { setBusy(false); }
  }
  const asking = (how: "send_back" | "reject", name: string) => <button type="button" disabled={off} onClick={e => { from.current = e.currentTarget; setNote({ ...note, how }); after(() => why.current?.focus()); }}>{name}</button>;
  const choice = (value: string, text: string, says?: string) => <label key={value} className="check"><input type="radio" name="proof" value={value} checked={answer === value} onChange={() => setProof({ of: about(q), value })} /><span>{text}{says && <span className="note"> {says}</span>}</span></label>;
  return <section className="panel decide"><h2>Your decision</h2>
    {q && <><fieldset className="boxed"><legend>What proves {q.where}?</legend><p className="quote">{q.text}</p>{q.sources.map((x, n) => choice(String(n), x.where, x.sentence ? `It says: “${x.sentence}”` : x.proves && `It proves: ${x.proves}`))}{choice(NOTHING, "Nothing sufficient")}
      <p className="note">Answer to be able to decide. The answer stays in the history.</p></fieldset><p className="notice" aria-live="polite" hidden={!nope}>{nope && `You have said that nothing proves ${q.where}. Send it back or edit it.`}</p></>}
    {asks && <><Solves stops={data.stops} answers={solved} answer={(stop, solves) => setSolved({ ...solved, [stop]: solves })} /><p className="note">Answer to be able to approve it.</p></>}
    {!!both.length && <fieldset className="boxed"><legend>Two texts that look opposite, and somebody says that both are right</legend>{both.map(x => <p key={`${x.card} ${x.other}`}>“{x.said.join("")}” and “{x.published.join("")}” {x.by} says: “{x.reason}”</p>)}<label className="check"><input type="checkbox" checked={!unread} onChange={e => setAgrees(e.target.checked ? said : "")} /><span>I agree: both can be told to customers</span></label><p className="note">Without it, it cannot be approved.</p></fieldset>}
    {!!places.length && <NextLook review={data.review!} places={places} pick={(key, day) => setDays({ ...days, [key]: day })} />}
    {aside && <p className="notice"><span>To approve it, read first what the author set aside in <a href="#invented">With invented customers</a>, and say that you agree.</span></p>}
    {data.rules?.waits && <p className="notice">To approve it, classify first the cases of the rule that changes.</p>}
    <div className="row ways"><button type="button" disabled={off || !!data.rules?.waits || unsaid || unread || aside || nope} onClick={() => go("approve")}>Approve</button>{data.edit && <button type="button" disabled={busy} onClick={() => desk.visit(`/drafts/${id}`, { edit: 1 })}>Edit</button>}{asking("send_back", "Send back")}{asking("reject", "Reject")}</div>
    {data.edit && <p className="note">If you edit, you become an author. {data.if_edited.length ? `When you finish, ${or(data.if_edited)} will sign.` : "Nobody else can sign it then, so it could not be sent."}</p>}
    <div className="stack boxed" hidden={!note.how}><label className="field"><span>{note.how === "reject" ? "Why it is rejected" : "What has to be put right"}</span><textarea ref={why} rows={3} maxLength={2000} value={note.text} onChange={e => setNote({ ...note, text: e.target.value })} /></label>
      <div className="row"><button type="button" disabled={off} onClick={() => go(note.how!)}>{note.how === "reject" ? "Reject it" : "Send it back"}</button><button type="button" className="plain" onClick={() => { setNote({ ...note, how: null }); after(() => from.current?.focus()); }}>Cancel</button></div></div>
    <Wrong>{wrong}</Wrong></section>;
}

/** Before which day each piece has to be looked at again */
function NextLook({ review, places, pick }: { review: Dates; places: { p: Dates["pieces"][number]; x: Dates["pieces"][number]["places"][number]; key: string; day: string }[]; pick: (key: string, day: string) => void }) {
  return <fieldset className="boxed"><legend>Before which day does somebody have to look at it again?</legend>
    {places.map(({ p, x, key, day: chosen }) => <label key={key} className="field narrow">“{p.title}”{x.name && ` in ${x.name}`}<input type="date" min={following(review.first)} required={x.needed} value={chosen} onChange={e => pick(key, e.target.value)} />
      <small>{x.needed ? p.level === "high" ? "Compulsory: it is high risk." : "Compulsory: the date that it had has passed." : "Optional."} {x.now ? `Now: before ${day(x.now)}.${x.needed ? "" : " If you leave it empty, that one stays."}` : "Now it has none."}</small></label>)}
    <Crowded chosen={places.map(({ p, day }) => ({ topic: p.topic, card: p.card, day }))} topics={review.topics} most={review.most} />
    <p className="note">{review.stops ? "If that day comes and nobody has done it, the chat stops using what states a price, a deadline or a requirement. The rest goes on, and its owner sees it overdue." : "If that day comes and nobody has done it, its owner sees it overdue. The chat goes on using it."}</p></fieldset>;
}

export function Afterwards({ data }: { data: Review }) {
  const n = data.signers.length, d = data.draft, people = `${n} different people have to sign.`;
  return <section className="panel"><h2>After your signature</h2><p>{d.on ? `${n === 1 ? "Your signature is enough." : people} It is published on ${on(d.on)}, when the day begins, in all countries at once.` : d.together?.others.some(x => x.state !== "scheduled") ? "It is published when the others that go with it are signed too, all at once."
    : n === 1 ? "Your signature is enough: it is published at once." : `${people} It is published with the last signature. You will see what the others say when you have decided.`}</p>{n > 1 && <Signers all={data.signers} />}
    {data.will_tell.length ? <><p>These people will be told:</p><ul>{data.will_tell.map(p => <li key={`${p.name} ${p.of}`}>{p.name}, {p.of}</li>)}</ul></> : <p>Nobody else has to be told.</p>}</section>;
}
