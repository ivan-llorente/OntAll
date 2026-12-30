"use client";
// "With invented customers", in a draft: who would not get the right answer, against what the source says, and what somebody says of each one. And the same for whoever signs.
// It starts by itself a while after the last change, if the settings say so. Everything else that costs money says how much before.
import { type ReactNode, useEffect, useRef, useState } from "react";
import type { Desk, Refused } from "@/lib/desk";
import { and, many, when } from "@/lib/words";
import { Area, type Engine, Fold, NoModel, price, Table, useAfter, useHold, Wrong } from "./parts";
import { To } from "./to";

const WAIT = 1500, QUIET = 25_000;      // between two looks at a round, and without writing before one starts by itself
const WAYS: Record<string, string> = { "In a hurry, with typing mistakes and no capitals.": "in a hurry", "Polite and a bit worried.": "worried", "Insists: somebody told them something more favourable, and says so once.": "insists" };
const PLACE = { topic: "The topic: the assistant did not open the one of this article.", content: "The content: the article does not give that figure there.", reply: "The assistant had your article in front. Compare it with the source first: it cannot say what the article leaves out." };
const PROBLEM = { missing: "The answer did not say it.", against: "The answer says something else.", extra: "Nothing written says it.", silent: "The assistant did not answer." };
const STATE = { fine: "Right", handed: "Passed to a person", not_raised: "It did not come up", wrong: "Not right" };
const SAID = { mistaken: "The customer is wrong", accept: "Accepted as it is", asked: "Its owner has been asked" };

type Source = { name: string; source?: number };
type Answer = keyof typeof SAID;
export type Customer = {
  id: number; article: string; card: string; country: string; market: string; language: string; way: string; asks: string; wants: string; hides: string; fact: string; quote: string; sentence: string[]; sources: Source[]; n: number; wrong: number; state?: keyof typeof STATE;
  problems: { kind: keyof typeof PROBLEM; what: string; why: string }[]; place?: keyof typeof PLACE; answer?: Answer; reason: string; by?: string; reply?: { by: string; text: string }; said: ["customer" | "assistant" | "button", string][]; serious?: boolean };
type Data = {
  state: "off" | "closed" | "nothing" | "open"; can: boolean; engine: Engine; rounds: number; cap?: number; spent: number; customers: Customer[]; waiting: number; missing: Record<Round, number>; unread: boolean; buildable: boolean; cost: Record<Round, number | null>; left: number; auto: boolean;
  articles: { card: string; name: string; sources: string[]; sentences: string[]; confirmed: boolean }[]; run?: { round: Round; planned: number; done: number; before: number; stopping: boolean; sends: boolean }; last?: { round: Round; over?: number; is_over: boolean; sends: boolean; stuck?: string } };
type Round = "short" | "full";
type Page = { changed: unknown; ready: () => Promise<boolean>; revision: () => number; /** Goes to the text of an article */ correct?: (card: string) => void; painted: () => void };

/** The conversation, with the words that nothing written says marked */
function Talk({ c }: { c: Customer }) {
  const extra = c.problems.filter(p => p.kind === "extra").map(p => p.what);
  const marked = (text: string): ReactNode => { const x = extra.find(x => text.includes(x)); if (!x) return text; const at = text.indexOf(x); return <>{text.slice(0, at)}<mark>{x}</mark>{marked(text.slice(at + x.length))}</>; };
  return <div className="said" tabIndex={0} role="group" aria-label={`Invented conversation, ${c.country}`}>{c.said.map(([who, text], n) => who === "button" ? <p key={n} className="note">The customer presses yes.</p> : <div key={n} className={`msg${who === "customer" ? " me" : ""}`}><small>{who === "customer" ? "Invented customer" : "Assistant"}</small>{who === "customer" ? text : marked(text) || "It says nothing."}</div>)}</div>;
}
/** The words that a customer has to be told, in their sentence */
export const Words = ({ all: [before, words, rest] }: { all: string[] }) => before || rest ? <>{before}<mark>{words}</mark>{rest}</> : <>{words}</>;
const Quote = ({ c }: { c: Customer }) => <div className="stack tight"><h4>The source says</h4><p>“<Words all={c.sentence} />” {c.sources.map((s, n) => <span key={s.name}>{!!n && ", "}{s.source ? <To href={`/sources/${s.source}`}>{s.name}</To> : <span className="note">{s.name}</span>}</span>)}</p></div>;
const Went = ({ c }: { c: Customer }) => <div className="stack tight"><h4>What went wrong</h4>{c.problems.map((p, n) => <p key={n}>{PROBLEM[p.kind]}{p.kind === "extra" && <> “{p.what}”{p.why && <span className="note"> {p.why}</span>}</>}</p>)}{c.place && <p className="note">{PLACE[c.place]}</p>}</div>;
const who = (c: Customer) => `${c.country}, in ${c.language}${WAYS[c.way] ? `, ${WAYS[c.way]}` : ""}`;

export function Invented({ desk, id, changed, ready, revision, correct, painted }: Page & { desk: Desk; id: number }) {
  const [d, setData] = useState<Data | null>(null), [error, setError] = useState(""), [busy, setBusy] = useState(false), [writing, setWriting] = useState<{ of: number; as: Answer; text: string } | null>(null);
  const box = useRef<HTMLElement>(null), hold = useHold(box), after = useAfter(), on = useRef({ turn: 0, seen: "", run: false, sends: false, timer: undefined as ReturnType<typeof setTimeout> | undefined, quiet: undefined as ReturnType<typeof setTimeout> | undefined }).current;
  const again = (ms: number) => { clearTimeout(on.timer); on.timer = setTimeout(load, ms); };

  function take(got: Data) {
    clearTimeout(on.timer); clearTimeout(on.quiet);
    if (got.run) again(WAIT); else if (got.auto) on.quiet = setTimeout(itself, QUIET);
    if (on.run && !got.run) {
      if (got.state === "closed" && on.sends) { desk.say("The invented customers got the right answer, and it was sent to be signed."); desk.visit(`/drafts/${id}`); return; }
      desk.say(got.left ? `${many(got.left, "invented customer")} would not get the right answer.` : "The invented customers have finished.");
    }
    on.run = !!got.run; on.sends = !!got.run?.sends;
    const next = JSON.stringify(got); if (next === on.seen) return;
    on.seen = next; const back = hold(); setData(got); back(); painted();
  }
  async function load() {
    clearTimeout(on.timer); const now = ++on.turn;
    try { const got = await desk.call<Data>("rehearsal_get", { id }); if (now === on.turn && desk.alive()) take(got); }
    catch (e) { if (now === on.turn && desk.alive()) { setError((e as Error).message); if (on.run) again(WAIT * 3); } }
  }
  useEffect(() => { clearTimeout(on.quiet); again(d ? 700 : 0); return () => { clearTimeout(on.timer); clearTimeout(on.quiet); }; }, [changed]);
  /** Nobody has written for a while */
  async function itself() { if (!desk.alive()) return; try { take(await desk.call<Data>("rehearsal_start", { id, revision: revision(), round: "short", itself: true })); } catch { load(); } }
  async function send(name: string, args: object, done = "") {
    const back = hold(); setBusy(true); setError("");
    try { const got = await desk.call<Data>(name, { id, ...args }); if (!desk.alive()) return false; take(got); if (done) desk.say(done); return true; } catch (e) { setError((e as Error).message); if ((e as Refused).status === 409) load(); return false; } finally { setBusy(false); back(); }
  }
  async function begin(round: Round, sure = false) {
    setBusy(true); const saved = await ready(); setBusy(false);
    if (!saved) return setError("First settle what is above: the last change is not saved.");
    await send("rehearsal_start", { revision: revision(), round, ...(sure ? { sure } : {}) }, "The invented customers are asking…");
  }
  async function say(all: Customer[], as: Answer | null, reason = "") {
    for (const c of all) if (!await send("rehearsal_answer", { customer: c.id, answer: as, reason })) return;
    setWriting(null); desk.say(as ? `${SAID[as]}. Saved.` : "Taken back."); after(() => box.current?.focus({ preventScroll: true }));
  }

  /** Those that fail for the same sentence of the source are one problem */
  const grouped = (all: Customer[]) => [...Map.groupBy(all, c => `${c.card} ${c.quote}`).values()];
  function failure(all: Customer[], d: Data) {
    const c = all[0], open = writing?.of === c.id ? writing : null, start = (as: Answer) => { setWriting({ of: c.id, as, text: "" }); };
    return <div key={c.id} className="stack boxed lost invented"><div className="row"><h3>{all.length === 1 ? "A customer" : many(all.length, "customer")} would not get the right answer</h3><span className="note push">{c.country}. {c.wrong} of {c.n} {c.n === 1 ? "time" : "times"}</span></div>
      <p>{c.wants}{!/[.?!]$/.test(c.wants) && "."}{c.hides && <> <span className="note">Says only later, or if asked: {c.hides}</span></>}</p>
      {all.length > 1 && <p className="note">The same happens in {and(all.slice(1).map(x => `${x.country} (${x.wrong} of ${x.n})`))}.</p>}
      <Talk c={c} /><Quote c={c} /><Went c={c} />
      {c.answer && <div className="notice"><div className="stack tight"><p><b>{SAID[c.answer]}.</b> {c.reason && `“${c.reason}”`} {c.by}.</p>{c.reply && <p>{c.reply.by} answers: “{c.reply.text}”</p>}{c.answer === "asked" && <p className="note">{c.reply ? "Now correct the text, or say that the customer is wrong." : "The draft waits until somebody corrects the text or answers below."}</p>}</div></div>}
      {d.can && <><div className="row">{correct ? <button type="button" className="main" disabled={busy} onClick={() => correct(c.card)}>Correct the text</button> : <To className="button main" href={`/drafts/${id}`} more={{ kind: "article", card: c.card }}>Correct the text</To>}
        {c.answer !== "mistaken" && <button type="button" id={`mistaken-${c.id}`} disabled={busy} onClick={() => start("mistaken")}>The customer is wrong</button>}{!all.some(x => x.serious) && c.answer !== "accept" && <button type="button" disabled={busy} onClick={() => start("accept")}>I accept it</button>}
        {!c.answer && <button type="button" className="plain" disabled={busy} onClick={() => start("asked")}>I do not know, ask its owner</button>}{c.answer && <button type="button" className="plain" disabled={busy} onClick={() => say(all, null)}>Take back the answer</button>}</div>
        {open && <div className="stack boxed"><Area key={open.as} focus label={open.as === "mistaken" ? "Why what it expected is not right" : open.as === "accept" ? "Why it is fine as it is" : "What you want to ask, if you want to add something"} help={open.as === "asked" ? "It goes to whoever answers for this topic. Their answer changes nothing by itself." : "Whoever signs reads it, and has to agree."} value={open.text} set={text => setWriting({ ...open, text })} />
          <div className="row"><button type="button" disabled={busy} onClick={() => say(all, open.as, open.text)}>{open.as === "asked" ? "Ask" : "Save"}</button><button type="button" className="plain" onClick={() => setWriting(null)}>Cancel</button></div></div>}
        {!c.answer && <p className="note">{all.some(x => x.serious) ? "A figure, a scam or money cannot be accepted as it is. " : ""}It cannot be sent to be signed until somebody answers.</p>}</>}</div>;
  }
  const unsourced = (d: Data) => d.articles.map(a => <div key={a.card} className="notice"><div className="stack"><p><b>“{a.name}” has no source that can be read</b>, so nothing says what a customer has to be told. Whoever signs will see “Not checked with a source”.</p>
    {!!a.sentences.length && <><p>{a.confirmed ? "Somebody has confirmed these figures and conditions:" : "Look at its figures and conditions one by one:"}</p><ul>{a.sentences.map((s, n) => <li key={n}>{s}</li>)}</ul></>}
    <p className="note">To have it checked, load its document in <To href="/sources">Sources</To> and write its name in the source of the article, or copy there what the source says.</p>
    {!a.confirmed && d.can && <div className="row"><button type="button" disabled={busy} onClick={() => send("rehearsal_confirm", { card: a.card, sentences: a.sentences }, "Confirmed. Whoever signs will see that it was not checked with a source.")}>They are right</button></div>}</div></div>);
  const running = (r: NonNullable<Data["run"]>) => <div className="boxed stack"><div className="row"><p>{r.before ? `It waits for its turn: ${r.before} before it.` : !r.planned ? "Reading the source…" : `${r.done} of ${r.planned} conversations.`}</p><div className="push"><button type="button" id="invented-stop" disabled={busy || r.stopping} onClick={() => send("rehearsal_stop", {})}>{r.stopping ? "Stopping…" : "Stop"}</button></div></div>
    <progress max={r.planned || 1} value={r.done} aria-label="Conversations done" />{r.sends && <p>You can close this page. If all goes well, it is sent to be signed by itself. If not, you will see it in your inbox.</p>}</div>;

  function shown(d: Data) {
    const bad = d.customers.filter(c => c.wrong && !["mistaken", "accept"].includes(c.answer ?? "")), aside = d.customers.filter(c => c.wrong && ["mistaken", "accept"].includes(c.answer ?? "")), rest = d.customers.filter(c => c.n && !c.wrong), asked = d.customers.filter(c => c.n), most = Math.max(0, ...asked.map(c => c.n)), done = !d.unread && !d.missing.full;
    const sources = d.unread || d.waiting || d.customers.length, over = d.last?.is_over;
    return <>
      {!!asked.length && <p>{many(asked.length, "customer")} {asked.length === 1 ? "has" : "have"} asked about this, {most === 1 ? "once" : `up to ${most} times`}{asked.length > 1 && " each"}. {bad.length ? <b className="wrong">{bad.length} did not get the right answer.</b> : aside.length ? "Nobody is left without an answer from you." : "None got a wrong answer."}</p>}
      {!asked.length && !!sources && !d.run && <p>Invented customers ask the real assistant about what you have written, and what it answers is compared with the source. They ask {d.auto ? "by themselves a moment after you stop writing, and again" : "again"} before it is signed.</p>}
      {d.run && running(d.run)}
      {!d.run && d.last?.stuck && !over && <p className="notice">{d.last.stuck}</p>}
      {!d.run && over && <div className="notice"><div className="stack tight"><p>{d.last!.over == null ? "The price of this model is not known, so the limit of the draft cannot be kept." : `What is left would cost ${price(d.last!.over)}.`} This draft has spent {price(d.spent)}, and its limit is ${d.cap}. Nothing else has been asked.</p>
        {d.can && <div className="row"><button type="button" disabled={busy || !d.engine.ready} onClick={() => begin(d.last!.round, true)}>Go on all the same{d.last!.sends ? ", and send it" : ""}</button></div>}</div></div>}
      {grouped(bad).map(all => failure(all, d))}
      {unsourced(d)}
      {!!aside.length && <Fold title={`${many(aside.length, "customer")} set aside`}><div className="stack">{grouped(aside).map(all => failure(all, d))}</div></Fold>}
      {!!rest.length && <Fold title={bad.length || aside.length ? `The other ${rest.length}` : rest.length === 1 ? "See it" : `See all ${rest.length}`}><Table heads={["Customer", "What was looked for", "Result"]} rows={rest.map(c => ({ key: c.id, cells: [who(c), c.fact, `${STATE[c.state!]}, ${c.n} ${c.n === 1 ? "time" : "times"}`], under: [<Fold key="talk" title={`Read what ${c.country} was told`}><Talk c={c} /></Fold>] }))} /></Fold>}
      {!!sources && !d.run && !done && d.can && !over && (d.engine.ready ? <div className="stack tight"><div className="row"><button type="button" id="invented-go" disabled={busy || !d.buildable} onClick={() => begin("full")}>{asked.length ? "Ask what is missing now" : "Ask them now"}{!d.unread && ` · ${many(d.missing.full, "conversation")} · ${price(d.cost.full)}`}</button></div>
        {!d.buildable && <p className="note">First put right what is above: the assistant cannot use the draft as it is.</p>}</div> : <NoModel engine={d.engine} />)}
      {!!sources && <p className="note small">{[!!d.spent && `This draft has spent ${price(d.spent)}${d.cap ? ` of $${d.cap}` : ""}.`, `Each one asks ${d.rounds === 1 ? "once" : `${d.rounds} times`} before it is signed, and only about what has changed.`, `It calls ${d.engine.model} with your key.`, "The customers and their data are invented."].filter(Boolean).join(" ")}</p>}</>;
  }
  if (!d || d.state !== "open") return <Wrong>{error}</Wrong>;
  return <section className="panel improve" id="invented" tabIndex={-1} ref={box}><h2>With invented customers</h2><div className="stack wide">{shown(d)}</div><Wrong>{error}</Wrong></section>;
}

// ---- For whoever signs

export type Tried = { state: "off" | "nothing" | "tried" | "unchecked"; rows: Customer[]; right: number; aside: number; rounds: number; countries: number; model?: string; at?: string; sources: string[]; unchecked: { name: string; confirmed: boolean }[] };

/** `agrees`: whether they have said that they agree with what the author set aside. Without `agree`, it can only be read */
export function Asked({ t, agrees, agree }: { t?: Tried; agrees: boolean; agree?: (yes: boolean) => void }) {
  if (!t || t.state === "nothing") return null;
  if (t.state === "off") return <section className="panel"><h2>With invented customers</h2><p>Nobody asked: they are turned off in Settings.</p></section>;
  const aside = t.rows.filter(c => c.answer === "mistaken" || c.answer === "accept"), other = t.rows.length - t.right - aside.length;
  return <section className="panel" id="invented"><h2>With invented customers</h2><div className="stack">
    {!!t.rows.length && <p><b>{t.right} of {t.rows.length} got the right answer</b>, {t.rounds === 1 ? "once" : `${t.rounds} times`} each, in {many(t.countries, "country").replace("countrys", "countries")}.{!!aside.length && ` The author set ${aside.length} aside.`}{!!other && ` With ${other}, it was passed to a person or did not come up.`}</p>}
    {t.unchecked.map(a => <p key={a.name} className="notice"><span><b>Not checked with a source: “{a.name}”.</b> {a.confirmed ? "Its author says that its figures and conditions are right. " : ""}Look at them yourself before you sign.</span></p>)}
    {!!aside.length && <><Table heads={["Customer", "What happened", "What the author says"]} rows={aside.map(c => ({ key: c.id, cells: [<>{who(c)}<div className="note">{c.wants}</div></>, <>{c.wrong} of {c.n} times. {c.problems.map((p, n) => <span key={n}>{PROBLEM[p.kind]} {p.kind === "extra" && `“${p.what}” `}</span>)}<div className="note">The source says: “<Words all={c.sentence} />”</div></>, <><b>{SAID[c.answer!]}.</b> “{c.reason}” <span className="note">{c.by}</span></>] }))} />
      {agree && <label className="check"><input type="checkbox" id="invented-agree" checked={agrees} onChange={e => agree(e.target.checked)} />I have read it and I agree</label>}</>}
    {!!t.rows.length && <Fold title="Read the conversations"><div className="stack">{t.rows.map(c => <Fold key={c.id} title={`${who(c)}: ${c.state ? STATE[c.state].toLowerCase() : "not asked"}`}><div className="stack"><p>{c.asks}</p><Talk c={c} /><Quote c={c} /></div></Fold>)}</div></Fold>}
    <p className="note">{[t.sources.length && `Compared with ${and(t.sources)}.`, t.model && t.at && `Asked to ${t.model}, ${when(t.at)}.`, "The customers are invented. They find mistakes, but they do not prove that there are none."].filter(Boolean).join(" ")}</p></div></section>;
}
