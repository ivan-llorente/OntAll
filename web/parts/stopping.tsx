"use client";
// Stopping a piece that is doing harm, and everything until customers get it again. The same parts in the page of the piece, in its versions, in the inbox and in a review.
// One person stops it with two clicks, before anything else has come from the server. Nobody brings it back alone.
import { type ReactNode, useEffect, useRef, useState } from "react";
import type { Desk, Refused } from "@/lib/desk";
import { and, many, or, when } from "@/lib/words";
import { Area, Fold, useAct, useAfter } from "./parts";
import { To } from "./to";

const LONGEST = 300;     // letters of a temporary text
type Texts = Record<string, string>;
export type Request = { id: number; by: string; says: string; at: string; reason?: string; what: "resume" | "temporary" | "restore"; texts?: Texts; missing: string[]; can: boolean; signers: string[]; mine: boolean };
export type Stop = {
  id: number; kind: string; card: string; name: string; by: string; at: string; where?: string; department: string; reason?: string; says: string; expired?: boolean; over?: boolean; until?: string; taken?: { by: string }; requests: Request[];
  temporary?: { by: string; signed_by: string; until: string }; can: Partial<Record<"take" | "reason" | "resume" | "temporary" | "restore", boolean>>; asks?: boolean; same: string[] };
type Stops = { stops: Stop[]; can: string[]; countries: Texts; languages: Texts; original: string; checked?: number };
type Preview = { original: string; says: Texts; prepared: boolean; languages: Texts; department: string; waiting?: Record<string, number>; sent?: Record<string, number>; hours: { market: string; always: boolean; open: boolean | null; until: string; opens: string; zone: string }[] };
type Again = (said?: string) => Promise<void>;
type Send = (name: string, given: object, said: string | ((got: { missing: string[] }) => string)) => Promise<boolean>;

const path = (s: { kind: string; card: string }) => `/content/${s.kind}/${encodeURIComponent(s.card)}`;
const hour = (iso: string) => { const d = new Date(iso); return new Date().toDateString() === d.toDateString() ? d.toLocaleTimeString("en-GB", { hour: "2-digit", minute: "2-digit", timeZoneName: "short" }) : when(iso); };
const Says = ({ texts, names, original }: { texts: Texts; names: Texts; original: string }) => <dl className="facts">{Object.entries(texts).filter(([k]) => k !== original).flatMap(([k, t]) => [<dt key={k}>{names[k] ?? k}</dt>, <dd key={`${k} says`}>{t}</dd>])}</dl>;

/** What everybody has to know of a stop. `far`: from another page, so it has the name of the piece and a way to it. `of`: what is stopped is the topic of the piece */
export function Stopped({ s, far, of }: { s: Stop; far?: boolean; of?: boolean }) {
  const open = far && <To className="button" href={path(s)}>Open it</To>;
  if (s.expired) return <div className="notice bad stop-band">      {/* nobody has stopped it: its review date has passed. "Still correct" or another version end it */}
    <div className="stack tight">
      <div className="row"><span className="tag bad">{s.kind === "policy" ? "Overdue" : "Not used now"}</span><p>{far && <><b>{s.name}</b>. </>}{s.reason} {s.kind === "policy" ? "Its condition is still checked, but the chat no longer gives its message" : "The chat does not use it"}{s.where && ` ${s.where}`}. Customers hear “{s.says}”, and are passed to {s.department}.</p></div>
      <p className="note">It is used again when somebody says that it is still correct, or when another version is signed.</p>
    </div>{open}
  </div>;
  const notes = [s.over && "The time that was set has come. It does not come back by itself.", s.taken && `${s.taken.by} is looking at it.`, ...s.requests.map(r => `${r.by} has asked ${r.says}.`)].filter(Boolean) as string[];
  return <div className="notice bad stop-band">
    <div className="stack tight">
      <div className="row"><span className="tag bad">Stopped</span><p>{far ? <><b>{s.name}</b>. </> : of && <b>Its topic, “{s.name}”. </b>}Stopped by {s.by}, {hour(s.at)}{s.where && `, ${s.where}`}. Customers are passed to {s.department}.</p></div>
      {notes.map(n => <p key={n} className="note">{n}</p>)}
    </div>{open}
  </div>;
}

/** What is stopped of a piece. The page does not fail if this does */
export const stops = (desk: Desk, kind: string, card: string): Promise<Stops | string> => desk.call<Stops>("stop_list", { kind, card }).catch(e => (e as Error).message);

/** The button "Stop now" of a piece, if this person may, and the node with its panel or with what is stopped. `first`: what `stops` brought.
 *  `markets`: the countries that are already chosen in the panel. `begin`: it opens at once. `then`: what to do once it is stopped */
export function useStopper(desk: Desk, kind: string, card: string, first: Stops | string, { markets, begin, then }: { markets?: string[]; begin?: boolean; then?: () => void } = {}): { button: ReactNode; node: ReactNode; none: boolean } {
  const got = typeof first === "string" ? null : first, [data, setData] = useState(got), [open, setOpen] = useState(!!begin && !!got?.can.length), [turn, setTurn] = useState(0), [extra, setExtra] = useState<{ text: string; bad?: boolean } | null>(null);
  const button = useRef<HTMLButtonElement>(null), node = useRef<HTMLDivElement>(null), after = useAfter();
  if (!data) return { button: null, none: false, node: <div className="stack stopping"><p className="notice">It could not be read whether this is stopped. {first as string}</p></div> };
  const show = (now: Stops, more: typeof extra = null) => { setData(now); setOpen(false); setTurn(t => t + 1); setExtra(more); after(() => (node.current?.querySelector<HTMLElement>("button, summary") ?? button.current)?.focus({ preventScroll: true })); };
  const again: Again = async said => { const now = await desk.call<Stops>("stop_list", { kind, card }); if (!desk.alive()) return; show(now); if (said) desk.say(said); };
  async function stop(given: object) {
    try {
      const made = await desk.call<Stops>("stop_now", { kind, card, ...given });
      if (!desk.alive()) return;
      show(made, made.checked ? { text: `${many(made.checked, "change")} already sent ${made.checked === 1 ? "is" : "are"} being read again in the system that holds the data.` } : null);
      desk.say(`Stopped.${made.checked ? ` ${many(made.checked, "change")} already sent will be checked now.` : ""}`); then?.();
    } catch (e) {
      if ((e as Refused).status !== 409) throw e;
      await again((e as Error).message).catch(() => {}); setExtra({ text: (e as Error).message, bad: true });
    }
  }
  return {
    none: !data.can.length && !data.stops.length,
    button: !!data.can.length && !open && <button type="button" className="danger" ref={button} onClick={() => setOpen(true)}>Stop now</button>,
    node: <div className="stack stopping" ref={node}>
      {open && <Panel desk={desk} kind={kind} card={card} data={data} markets={markets} stop={stop} close={() => { setOpen(false); after(() => button.current?.focus()); }} />}
      {data.stops.map(s => <One key={`${s.id ?? s.kind} ${turn}`} desk={desk} s={s} of={s.kind !== kind} data={data} again={again} />)}
      {extra && <p className={extra.bad ? "wrong" : "note"}>{extra.text}</p>}
    </div> };
}

/** It can be sent as soon as it opens */
function Panel({ desk, kind, card, data, markets, stop, close }: { desk: Desk; kind: string; card: string; data: Stops; markets?: string[]; stop: (given: object) => Promise<void>; close: () => void }) {
  const names = data.countries, mine = data.can, near = mine.filter(m => markets?.includes(m));
  const [chosen, setChosen] = useState(near.length ? near : mine), [until, setUntil] = useState<"version" | "time">("version"), [time, setTime] = useState(""), [preview, setPreview] = useState<Preview | "failed" | null>(null), { busy, run, wrong } = useAct(), go = useRef<HTMLButtonElement>(null), n = chosen.length;
  useEffect(() => {
    let on = true; go.current?.focus({ preventScroll: true });
    desk.call<Preview>("stop_preview", { kind, card }).then(p => on && setPreview(p), () => on && setPreview("failed"));
    return () => { on = false; };
  }, [desk, kind, card]);
  const got = preview === "failed" ? null : preview, others = got ? Object.keys(got.says).length > 1 : false;
  const send = () => run(() => stop({ markets: chosen, ...(until === "time" && time ? { until: new Date(time).toISOString() } : {}) }));
  return <section className="boxed stack stop-panel" aria-label="Stop now" onKeyDown={e => { if (e.key === "Escape") close(); }}>
    <h2>Stop now</h2>
    <p>Your signature is enough. As soon as you stop it, the chat will say:</p>
    <div className="stack tight">{got ? <>
      {kind === "action" && <h3>What the customer will hear</h3>}<p className="quote">{got.says[got.original]}</p>
      {got.prepared && <p className="note">It is the text prepared for this piece.</p>}
      {others && <Fold title="In the other languages"><Says texts={got.says} names={got.languages} original={got.original} /></Fold>}
    </> : <p className="note">{preview ? "The text could not be shown. You can stop it all the same: customers are passed to a person." : "Loading what it will say…"}</p>}</div>
    <div className="stack">{got && kind === "action" && <Figures p={got} chosen={chosen} names={names} />}</div>
    {mine.length > 1 && <fieldset><legend>Where</legend><div className="row">{mine.map(m => <label key={m} className="check"><input type="checkbox" checked={chosen.includes(m)} onChange={e => setChosen(e.target.checked ? [...chosen, m] : chosen.filter(x => x !== m))} />{names[m]}</label>)}</div></fieldset>}
    <fieldset><legend>Until</legend><div className="stack tight">
      <label className="check"><input type="radio" name="stop-until" checked={until === "version"} onChange={() => setUntil("version")} />Another version is published</label>
      <label className="check"><input type="radio" name="stop-until" checked={until === "time"} onChange={() => setUntil("time")} />A time</label>
      {until === "time" && <label className="field narrow">Until, in your time ({Intl.DateTimeFormat().resolvedOptions().timeZone})<input type="datetime-local" autoFocus value={time} onChange={e => setTime(e.target.value)} /><small>When it comes you are told, and it goes on stopped. It does not come back by itself.</small></label>}
    </div></fieldset>
    <div className="row">
      <button type="button" className="main stop-it" ref={go} disabled={!n || busy} onClick={send}>{Object.keys(names).length === 1 ? "Stop it" : n === mine.length && n > 1 ? `Stop in the ${n} countries` : n > 1 ? `Stop in ${n} countries` : `Stop in ${names[chosen[0]] ?? "…"}`}</button>
      <button type="button" className="plain" onClick={close}>Cancel</button><span className="note">The reason can be added later.</span>
    </div>
    {wrong}
  </section>;
}

function Figures({ p, chosen, names }: { p: Preview; chosen: string[]; names: Texts }) {
  const sum = (by: Record<string, number>) => Object.entries(by).reduce((n, [m, x]) => n + (chosen.includes(m) ? x : 0), 0);
  const open = (h: Preview["hours"][number]) => h.always ? "at any time" : h.open === null ? "hours not known" : new Intl.DateTimeFormat("en-GB", { weekday: h.open ? undefined : "short", hour: "2-digit", minute: "2-digit", timeZone: h.zone, timeZoneName: "short" }).format(new Date(h.open ? h.until : h.opens));
  return <>
    <ul>
      <li><b>Not confirmed yet: </b>{p.waiting ? `${many(sum(p.waiting), "change")} will not run` : "it could not be counted. None will run"}</li>
      <li><b>Already sent: </b>{p.sent ? `${many(sum(p.sent), "change")} will be checked` : "it could not be counted. They will be checked"}</li>
      <li><b>Who gets them: </b>{p.department}</li>
    </ul>
    <Fold title={`Hours of ${p.department}`}><ul>{p.hours.filter(h => chosen.includes(h.market)).map(h => <li key={h.market}>{names[h.market]}: {h.open && !h.always ? "open until " : h.open === false ? "closed, opens " : ""}{open(h)}</li>)}</ul></Fold>
  </>;
}

type Form = "reason" | "resume" | "temporary" | "restore";
/** What is stopped, with everything that this person can do about it */
function One({ desk, s, of, data, again }: { desk: Desk; s: Stop; of: boolean; data: Stops; again: Again }) {
  const [form, setForm] = useState<Form | null>(null), { busy, run, wrong } = useAct(() => again()), ways = useRef<HTMLDivElement>(null), after = useAfter(), can = of ? {} : s.can;
  if (s.expired) return <Stopped s={s} of={of} />;
  const send: Send = (name, given, said) => run(async () => { const got = await desk.call<{ missing: string[] }>(name, given); await again(typeof said === "function" ? said(got) : said); });
  const names: Record<Form, string> = { reason: s.reason ? "Change the reason" : "Write the reason", resume: "Resume as it was", temporary: "Say another text for 24 hours", restore: "Emergency restore" };
  const props = { desk, s, busy, send, data, close: () => { after(() => ways.current?.querySelector<HTMLElement>(`[data-way=${form}]`)?.focus()); setForm(null); } };
  return <div className="stack stop-one">
    <Stopped s={s} of={of} />
    <div className="stack inside-stop">
      <p>The chat says: <q>{s.says}</q></p>
      {s.temporary && <p className="note">A text of {s.temporary.by} for some hours, signed by {s.temporary.signed_by}. Until {when(s.temporary.until)}.</p>}
      <p className={s.reason ? undefined : "note"}>{s.reason ? `Why: “${s.reason}”` : "Nobody has written the reason yet."}</p>
      {s.until && !s.over && <p className="note">You will be told on {when(s.until)}. It does not come back by itself.</p>}
      {of && <To className="button" href={path(s)}>Open the topic</To>}
      {s.requests.map(r => <Asked key={r.id} r={r} data={data} send={send} busy={busy} />)}
      {Object.values(can).some(Boolean) && <div className="row" ref={ways}>
        {can.take && <button type="button" disabled={busy} onClick={() => send("stop_take", { stop: s.id }, "Noted. The others see that you are looking at it.")}>I will look at it</button>}
        {(["reason", "resume", "temporary", "restore"] as const).map(k => can[k] && <button key={k} type="button" data-way={k} onClick={() => setForm(k)}>{names[k]}</button>)}
      </div>}
      <div className="stack">{form === "reason" ? <Why {...props} /> : form === "resume" ? <Resume {...props} /> : form === "temporary" ? <Temporary {...props} /> : form === "restore" && <Restore {...props} />}</div>
      {wrong}
    </div>
  </div>;
}

type Given = { desk: Desk; s: Stop; busy: boolean; send: Send; data: Stops; close: () => void };
const Buttons = ({ text, off, go, close }: { text: string; off: boolean; go: () => void; close: () => void }) => <div className="row"><button type="button" className="main" disabled={off} onClick={go}>{text}</button><button type="button" className="plain" onClick={close}>Cancel</button></div>;

function Why({ s, busy, send, close }: Given) {
  const [reason, setReason] = useState(s.reason ?? "");
  return <div className="boxed stack"><Area label="Why it was stopped" rows={3} value={reason} set={setReason} focus /><Buttons text="Save the reason" off={busy} go={() => send("stop_reason", { stop: s.id, reason }, "Saved.")} close={close} /></div>;
}

function Resume({ s, busy, send, close }: Given) {
  const [reason, setReason] = useState("");
  return <div className="boxed stack"><h3>Resume as it was</h3><p>It comes back when another person signs it. Until then it goes on stopped.</p>
    <Area label="The cause, and what has been corrected" help="Whoever signs will read it." rows={3} value={reason} set={setReason} focus />
    <Buttons text="Ask to resume it" off={busy} go={() => send("stop_resume", { stop: s.id, reason }, "Asked. Another person signs it.")} close={close} /></div>;
}

function Temporary({ s, busy, send, data, close }: Given) {
  const [text, setText] = useState("");
  return <div className="boxed stack"><h3>Say another text for 24 hours</h3><p>It goes in the place of the text above, once another person signs it. After 24 hours the general message comes back, and it goes on stopped.</p>
    <Area label="What the chat says meanwhile" help="In English. It is translated by a program, and customers see that it is an automatic translation." rows={3} max={LONGEST} value={text} set={setText} focus />
    <Buttons text={busy ? "Translating…" : "Ask for its signature"} off={busy} close={close}
      go={() => send("stop_temporary", { stop: s.id, text }, got => `Asked. Another person signs it.${got.missing.length ? ` It is not translated to ${and(got.missing.map(k => data.languages[k] ?? k))}.` : ""}`)} /></div>;
}

type Version = { version: number; at: string; signed: string[]; text: string };
function Restore({ desk, s, busy, send, close }: Given) {
  const [versions, setVersions] = useState<Version[] | null>(null), [failed, setFailed] = useState(""), [chosen, setChosen] = useState<number | null>(null), [reason, setReason] = useState(""), none = versions?.length === 0;
  useEffect(() => {
    let on = true;
    desk.call<{ versions: Version[] }>("stop_versions", { stop: s.id }).then(({ versions }) => { if (on) { setVersions(versions); setChosen(versions[0]?.version ?? null); } }, e => on && setFailed(e.message));
    return () => { on = false; };
  }, [desk, s.id]);
  return <div className="boxed stack"><h3>Emergency restore</h3><p>It is published at once in every country when somebody who is on call signs it, and it ends the stop. It does not go through the usual review.</p>
    <div className="stack">{failed ? <p className="wrong">{failed}</p> : !versions ? <p className="note">Loading…</p> : none ? <p>There is no version to restore: only those that somebody signed, and that name nothing that is gone.</p> : <>
      <fieldset><legend>Which version</legend>{versions.map(v => <label key={v.version} className="check version"><input type="radio" name={`version-${s.id}`} checked={v.version === chosen} onChange={() => setChosen(v.version)} />
        <span><b>Version {v.version}</b><span className="note"> {when(v.at)}, signed by {and(v.signed)}</span><span className="two">{v.text}</span></span></label>)}</fieldset>
      <To href={`/versions/${s.kind}/${encodeURIComponent(s.card)}`}>Compare them</To>
    </>}</div>
    {none ? <div className="row"><button type="button" className="plain" onClick={close}>Cancel</button></div> : <>
      <Area label="Why that version is right" help="Whoever signs will read it." rows={3} value={reason} set={setReason} focus />
      <Buttons text={chosen === null ? "Restore" : `Restore version ${chosen}`} off={busy || chosen === null} go={() => send("stop_restore", { stop: s.id, version: chosen, reason }, "Asked. Somebody on call signs it.")} close={close} /></>}
  </div>;
}

const SIGN = { resume: ["Sign: resume it", "Resumed. Customers get it again."], temporary: ["Sign the text", "Signed. It lasts 24 hours."], restore: ["Sign: publish it now", "Published. Its owners have been told."] };
/** What somebody has asked for, with the buttons of whoever can sign it */
function Asked({ r, data, send, busy }: { r: Request; data: Stops; send: Send; busy: boolean }) {
  const [no, setNo] = useState(false), [reason, setReason] = useState("");
  return <div className="boxed stack">
    <h3>{r.by} asks {r.says}</h3><p className="note">{when(r.at)}</p>{r.reason && <p className="quote">{r.reason}</p>}
    {r.texts && <><p className="quote">{r.texts[data.original]}</p>{Object.keys(r.texts).length > 1 && <Fold title="Translated by a program"><Says texts={r.texts} names={data.languages} original={data.original} /></Fold>}
      {!!r.missing.length && <p className="note">Without a translation, these hear the general message: {and(r.missing.map(k => data.languages[k] ?? k))}.</p>}</>}
    {r.can ? <>
      <div className="row"><button type="button" className="main" disabled={busy} onClick={() => send("stop_sign", { request: r.id, decision: "approve" }, SIGN[r.what][1])}>{SIGN[r.what][0]}</button><button type="button" onClick={() => setNo(true)}>Reject</button></div>
      {no && <div className="stack"><Area label="Why it is rejected" value={reason} set={setReason} focus /><div className="row"><button type="button" disabled={busy} onClick={() => send("stop_sign", { request: r.id, decision: "reject", reason }, "Rejected.")}>Reject it</button></div></div>}
    </> : <p className="note">{r.signers.length ? `${or(r.signers)} can sign it.` : "Nobody can sign it now. Ask the access administrator."}</p>}
    {r.mine && <div className="row"><button type="button" disabled={busy} onClick={() => send("stop_withdraw", { request: r.id }, "Withdrawn.")}>Withdraw it</button></div>}
  </div>;
}

/** In a review: whether this version solves what it was stopped for. `answers`: {stop: true or false} */
export const Solves = ({ stops, answers, answer }: { stops: Stop[]; answers: Record<number, boolean>; answer: (stop: number, solves: boolean) => void }) => <>{stops.filter(s => s.asks).map(s => {
  const choice = (value: boolean, text: string) => <label className="check"><input type="radio" name={`solves-${s.id}`} checked={answers[s.id] === value} onChange={() => answer(s.id, value)} />{text}</label>;
  return <fieldset key={s.id} className="boxed"><legend>This piece is stopped. Does this version solve it?</legend><p><b>{s.name}</b>, stopped by {s.by}, {hour(s.at)}{s.where && `, ${s.where}`}.{s.reason && ` “${s.reason}”`}</p>
    {!!s.same.length && <p className="note">In {and(s.same)} it says the same as before, and it comes back there too.</p>}{choice(true, "Yes. The stop ends when it is published")}{choice(false, "No. It goes on stopped")}</fieldset>;
})}</>;
