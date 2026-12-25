"use client";
// The editor of a policy, /policies/<id>, or of an action, /policies/actions/<id>, with ?market= (what one country asks for) and ?draft=.
// Its three forms side by side, whether they say the same, and what would have happened with it. Code works all of that out; the AI is only called by the button that says how much it costs.
import { type ReactNode, useEffect, useRef, useState } from "react";
import { Screen, useRest } from "@/frame/screen";
import { askFor, type Desk, type Refused } from "@/lib/desk";
import { and, many } from "@/lib/words";
import { dates, NextReview } from "@/parts/dates";
import { Crumbs, Fold, NoModel, Origin, price, useAct, useAfter, Wrong } from "@/parts/parts";
import { Signature } from "@/parts/signature";
import { at, type Case, figures, type Kind, STATE, Told, WAY } from "@/parts/told";
import { To } from "@/parts/to";
import { Conditions } from "./conditions";
import type { Piece, Rule, Typed } from "./shared";

const NAMES = { rule: "What it says", if_fails: "What the customer hears if it is not met", say_if_not: "What the customer hears if it is not met", level: "What it takes to do it", policies: "Policies that it has to meet" };

export default function Policy() {
  const rest = useRest(), kind: Kind = rest[0] === "actions" ? "action" : "policy", id = kind === "action" ? rest[1] : rest[0];
  return <Screen name="policies" exact={false} load={async desk => {
    if (!id) { await desk.visit("/policies"); return null; }
    const asked = new URLSearchParams(location.search), market = asked.get("market"), draft = Number(asked.get("draft")), piece: Piece = { kind, card: id, ...(market ? { market } : {}), ...(draft ? { draft } : {}) };
    const [first, dated] = await Promise.all([desk.call<Rule>("policy_get", piece), dates(desk, kind, id)]);
    return { piece, first, dated };
  }}>{(desk, all) => all && <Editor desk={desk} {...all} />}</Screen>;
}

const now = (data: Rule, f: string) => data.fields[f].now ?? (["checks", "conditions", "policies"].includes(f) ? [] : "");
const fresh = (data: Rule): Typed => Object.fromEntries(Object.keys(data.fields).map(f => [f, structuredClone(now(data, f))]));

function Editor({ desk, piece: begin, first, dated }: { desk: Desk; piece: Piece; first: Rule; dated: Awaited<ReturnType<typeof dates>> }) {
  const [data, setData] = useState(first), [typed, setTyped] = useState(() => fresh(first)), [turn, setTurn] = useState(0), [saves, setSaves] = useState(0), [trying, setTrying] = useState(false), [failed, setFailed] = useState(""), [picked, setPicked] = useState(""), [saving, setSaving] = useState(false), [wrong, setWrong] = useState<ReactNode>(null);
  const piece = useRef(begin), busy = useRef(false), form = useRef<HTMLFormElement>(null), after = useAfter(), { kind, card } = begin, where = at(kind, card), d = data.draft, checks = kind === "policy" ? "checks" : "conditions", hears = kind === "policy" ? "if_fails" : "say_if_not";
  const sending = Object.fromEntries(Object.keys(data.fields).filter(f => JSON.stringify(typed[f]) !== JSON.stringify(now(data, f))).map(f => [f, typed[f]])), dirty = !!Object.keys(sending).length;
  const set = (f: string, value: unknown) => setTyped(t => ({ ...t, [f]: value })), reset = (got = data) => { setTyped(fresh(got)); setTurn(t => t + 1); };
  function came(got: Rule) { setData(got); if (got.draft) { piece.current.draft = got.draft.id; desk.move(where, { market: piece.current.market, draft: piece.current.draft }); } reset(got); }
  async function again() { try { const got = await desk.call<Rule>("policy_get", piece.current); if (desk.alive()) { setData(got); reset(got); attempt(got); } } catch (e) { desk.say((e as Error).message); } }
  const failing = (e: Refused): ReactNode => <>{e.message}{e.status === 409 && <> <button type="button" onClick={() => { setWrong(null); again(); }}>See how it is now</button></>}</>;

  /** Asks the gate again with the real decisions of the last days, if the rule has changed since the last time */
  async function attempt(data: Rule) {
    if (busy.current || !data.draft?.changed || !data.author || !["open", "returned"].includes(data.draft.state) || data.replay && !data.replay.old) return;
    busy.current = true; setTrying(true); setFailed("");
    try { const got = await desk.call<Rule>("policy_replay", { ...piece.current, draft: data.draft.id }); if (desk.alive()) { setData(got); desk.say(figures(got.replay!)); } } catch (e) { setFailed((e as Error).message); } finally { busy.current = false; setTrying(false); }
  }
  useEffect(() => { const t = setTimeout(() => attempt(first)); return () => clearTimeout(t); }, []);
  async function save() {
    setWrong(null); setSaving(true);
    try {
      const got = await desk.call<Rule>("policy_save", { ...piece.current, version: data.version, revision: d?.revision ?? 0, fields: sending });
      if (!desk.alive()) return;
      setSaves(n => n + 1); came(got); desk.say("Saved in the draft. Customers do not get it until somebody signs."); attempt(got);
    } catch (e) { const x = e as Refused; setWrong(failing(x)); if (x.field) after(() => (document.getElementById(`f-${x.field}`) ?? form.current?.querySelector<HTMLElement>(".condition select"))?.focus()); } finally { setSaving(false); }
  }
  async function wanted(c: Case, value: boolean) {
    try { const got = await desk.call<Rule>("policy_wanted", { ...piece.current, draft: d!.id, answers: { [c.n]: value } }); if (desk.alive()) setData(got); } catch (e) { desk.say((e as Error).message); setFailed((e as Error).message); }
  }
  /** A country picked with something typed: the second time it goes */
  function country(market: string) {
    if (!dirty || picked === market) return void desk.visit(where, { market });
    setPicked(market); setWrong("What you have written is not saved. Save it, or pick the country again to lose it."); after(() => form.current?.querySelector(".wrong[role=alert]:not(:empty)")?.scrollIntoView({ block: "center" }));
  }

  const text = (f: "rule" | "if_fails" | "say_if_not") => { const was = data.fields[f].before; return <div className="stack tight"><label className="field"><h3>{NAMES[f]}</h3><textarea id={`f-${f}`} rows={3} maxLength={5000} readOnly={!data.can} value={typed[f]} onChange={e => set(f, e.target.value)} /></label>{was && was !== now(data, f) && <p className="note">Before: “{was}”</p>}</div>; };
  const conditions = <Conditions data={data} field={checks} all={typed[checks]} set={all => set(checks, all)} turn={turn} />, sounds = <Sounds desk={desk} piece={piece.current} data={data} heard={!!now(data, hears)} came={came} failing={failing} />, source = <Source data={data} typed={typed} set={x => set("source", x)} turn={turn} />;
  return <>
    <div><Crumbs><To href="/policies">Policies</To></Crumbs><div className="head"><div><h1>{data.changed ? data.heading : data.name}</h1>
      <p className="row"><span className="tag">{data.country ?? "All countries"}</span><span className="note">{data.department}</span><span className="note">{d?.changed ? `Draft on version ${data.version}` : `Version ${data.version}`}</span>{data.says && <span className={WAY[data.way!] ?? "tag"}>{data.says}</span>}</p></div>
      <label className="field narrow">Country<select value={data.market ?? ""} onChange={e => country(e.target.value)}><option value="">All countries</option>{data.markets.map(m => <option key={m.id} value={m.id}>{m.own ? `${m.name}, its own` : m.name}</option>)}</select></label></div></div>
    <Top me={desk.me} data={data} where={where} market={piece.current.market} />
    <div className="stack wide">
      <form className="panel policy" ref={form} onSubmit={e => { e.preventDefault(); save(); }}><h2>{kind === "policy" ? "The rule, in its three forms" : "What it asks for"}</h2>
        {kind === "policy" ? <>{text("rule")}{conditions}{text("if_fails")}{sounds}{source}</> : <>{conditions}{text("say_if_not")}{sounds}
          <Level data={data} now={now(data, "level")} level={typed.level} set={x => set("level", x)} /><Policies data={data} now={now(data, "policies")} chosen={typed.policies} set={x => set("policies", x)} market={piece.current.market} />{source}</>}
        <Wrong>{wrong}</Wrong>{data.can && <div className="row"><button className="main" disabled={!dirty || saving}>{saving ? "Saving…" : "Save in the draft"}</button><button type="button" className="plain" disabled={!dirty} onClick={() => reset()}>Undo what is not saved</button></div>}</form>
      <Match data={data} />
      <NextReview desk={desk} kind={kind} card={card} first={dated} />
      <Past data={data} trying={trying} failed={failed} again={() => attempt(data)} wanted={wanted} />
      <div>{d?.changed && (data.author || ["open", "returned"].includes(d.state)) && <><Signature key={saves} desk={desk} id={d.id} changed={data} ready={async () => !dirty} revision={() => d.revision} sends="Send to review" here={again} />
        <p className="note">Whoever signs classifies {data.replay?.cases.length ? `a sample of ${many(Math.min(data.sample, data.replay.cases.length), "case")}` : "a sample of the cases that change"} without seeing your answers.</p></>}</div>
    </div>
  </>;
}

/** Where the rule is used, and what whoever is going to change it has to know first */
function Top({ me, data, where, market }: { me: Desk["me"]; data: Rule; where: string; market?: string }) {
  const d = data.draft;
  return <div className="stack">
    {!!data.used.length && <p className="note">Checked before: {data.used.map((a, n) => <span key={a.id}>{!!n && ", "}<To href={at("action", a.id)}>{a.name}</To></span>)}</p>}
    {!!data.where.length && <Fold title="By country"><ul>{data.where.map(w => <li key={w.name}>{w.name}: {w.says}</li>)}</ul></Fold>}
    {data.others.map(x => <div key={x.id} className="notice"><p>{x.by ? `${x.by} has` : "There is"} another draft with this rule, {STATE[x.state]}.</p><To className="button" href={where} more={{ market, draft: x.id }}>See it</To></div>)}
    {data.not_touched.map((x, n) => <div key={n} className="notice"><p>{and(x.markets.map(m => m.name))} {x.markets.length === 1 ? "has a text of its own and does" : "have texts of their own and do"} not change. Whoever reviews {x.markets.length === 1 ? "it" : "them"} is told when this is published.</p></div>)}
    {data.phases && d?.changed && <p className="notice">{data.phases}</p>}
    {d && ["in_review", "scheduled"].includes(d.state) ? <div className="notice"><p>This draft is {STATE[d.state]}. Withdraw the request to change it.</p><To className="button" href={`/reviews/${d.id}`}>See it as whoever signs</To></div>
      : d && !["open", "returned"].includes(d.state) ? <div className="notice"><p>This draft is {d.state} and does not change any more.</p><To className="button" href={where} more={{ market }}>See the rule as it is now</To></div>
      : !data.can && <p className="notice">You can read it, and not change it: that needs another permission. {askFor(me)}</p>}
    {!!d && d.pieces > 1 && <p className="note">This draft changes other pieces too. <To href={`/drafts/${d.id}`}>Open the draft</To></p>}
  </div>;
}

/** Where the rule comes from. A new figure without it cannot be approved. What is written here is added to the sources that already say what they prove */
function Source({ data, typed, set, turn }: { data: Rule; typed: Typed; set: (value: unknown) => void; turn: number }) {
  const was = now(data, "source"), kept = Array.isArray(was) ? was : null, title = <h3>Where it comes from</h3>;
  return <div className="stack tight">{kept && <>{title}<Origin sources={kept} /></>}{(data.can || !kept) && <label className="field">{kept ? "Another source" : title}
    <input key={turn} id="f-source" maxLength={500} readOnly={!data.can} defaultValue={!kept ? typed.source : typed.source.length > kept.length ? typed.source.at(-1).where : ""} onChange={e => { const x = e.target.value.trim(); set(!kept ? x : x ? [...kept, { where: x }] : kept); }} />
    <small>An address, or the name of a document. Whoever signs has to say what proves a new figure.</small></label>}</div>;
}

function Level({ data, now, level, set }: { data: Rule; now: string; level: string; set: (id: string) => void }) {
  const was = data.levels.find(x => x.id === data.fields.level.before);
  return <fieldset><legend><h3>{NAMES.level}</h3></legend>{data.levels.map(x => <label key={x.id} className="check"><input type="radio" name="level" checked={level === x.id} disabled={!data.can} onChange={() => set(x.id)} /><span><b>{x.name}</b> {x.says}</span></label>)}{was && was.id !== now && <p className="note">Before: {was.name}</p>}</fieldset>;
}

function Policies({ data, now, chosen, set, market }: { data: Rule; now: string[]; chosen: string[]; set: (all: string[]) => void; market?: string }) {
  const was: string[] = data.fields.policies.before ?? [], order = data.policies.filter(x => data.can || now.includes(x.id) || was.includes(x.id)).sort((a, b) => Number(now.includes(b.id)) - Number(now.includes(a.id)));
  return <fieldset><legend><h3>{NAMES.policies}</h3></legend>{order.length ? order.map(x => <div key={x.id} className="row"><label className="check"><input type="checkbox" checked={chosen.includes(x.id)} disabled={!data.can} onChange={e => set(e.target.checked ? [...chosen, x.id] : chosen.filter(y => y !== x.id))} />{x.rule}</label>
    <To className="go" href={at("policy", x.id)} more={{ market }} aria-label={`Open: ${x.rule}`}>Open it</To>{was.includes(x.id) !== now.includes(x.id) && <span className="tag">{was.includes(x.id) ? "Removed" : "New"}</span>}</div>) : <p>{data.policies.length ? "None." : "This company has no policies."}</p>}</fieldset>;
}

/** How the assistant words it in each language. It is asked to the model only by its button */
function Sounds({ desk, piece, data, heard, came, failing }: { desk: Desk; piece: Piece; data: Rule; heard: boolean; came: (got: Rule) => void; failing: (e: Refused) => ReactNode }) {
  const [asking, setAsking] = useState(false), { busy, run, failed } = useAct(), n = data.sounds.length;
  if (!heard || !data.spoken.length) return null;
  const hear = () => { setAsking(true); run(async () => { came(await desk.call<Rule>("policy_sound", piece)); desk.say("Here is how it sounds."); }).finally(() => setAsking(false)); };
  return <Fold title={`How it sounds to customers${n ? ` (${n})` : ""}`}><p className="note">The assistant words it again in each conversation, so this is a sample.</p>
    {!!n && <ul className="rows">{data.sounds.map(s => <li key={s.id} className="stack tight"><div className="row"><b>{s.language}</b><span className={s.by ? "tag good" : "tag"}>{s.by ? `Reviewed by ${s.by}` : "Nobody has reviewed it"}</span></div><p className="said-text">{s.text}</p>{!!s.lost.length && <p className="wrong">It does not say {and(s.lost)}.</p>}
      {s.reviews && <div className="row"><button type="button" disabled={busy} onClick={() => run(async () => { came(await desk.call<Rule>("policy_sounds_right", { ...piece, sound: s.id })); desk.say("Noted."); })}>It sounds right</button></div>}</li>)}</ul>}
    {data.can && (data.engine.ready ? <div className="row"><button type="button" disabled={busy} onClick={hear}>{asking ? "Asking the model…" : n || failed ? "Hear it again" : `Hear it in ${and(data.spoken)}`}</button><span className="note">One call to {data.engine.model}, {price(data.cost)}. It reads what is saved.</span></div> : <NoModel engine={data.engine} />)}
    <Wrong>{failed && failing(failed)}</Wrong></Fold>;
}

/** Whether its forms say the same */
const Match = ({ data }: { data: Rule }) => <section className="panel" aria-live="polite"><h2>Do they match?</h2>
  {data.undefined.length || data.notes.length ? <ul className="rows">{data.undefined.map((x, n) => <li key={`term ${n}`}><span className="tag wait">Define it</span> {x.text}</li>)}{data.notes.map((x, n) => <li key={n}><span className={x.ok ? "tag good" : "tag bad"}>{x.ok ? "The same" : "Look at it"}</span> {x.text}</li>)}</ul> : <p>Code finds no figure in one form that is missing from the others.</p>}
  <p className="note">Code only compares figures and terms, of what is saved. {data.undefined.length ? "It cannot be sent until its terms are defined." : "A person reads the rest."}</p>
  {!!data.reports && <p>The staff has reported it {data.reports === 1 ? "once" : `${data.reports} times`}. <To href="/inbox">See the inbox</To></p>}</section>;

/** What would have happened with the rule in the real decisions of the last days */
function Past({ data, trying, failed, again, wanted }: { data: Rule; trying: boolean; failed: string; again: () => void; wanted: (c: Case, value: boolean) => Promise<void> }) {
  const [busy, setBusy] = useState(false), d = data.draft, r = data.replay, real = r?.cases.filter(c => c.real).length ?? 0, left = r?.cases.filter(c => c.wanted == null).length, classifies = data.author && ["open", "returned"].includes(d?.state ?? "") && !r?.old;
  const answer = (c: Case, value: boolean, name: string) => <button type="button" aria-pressed={c.wanted === value} disabled={!classifies} onClick={() => { if (busy) return; setBusy(true); wanted(c, value).finally(() => setBusy(false)); }}>{name}</button>;
  return <section className="panel" aria-busy={trying}><h2>What would have happened in the last 90 days</h2>
    {failed && <div className="notice bad"><p>{failed}</p><button type="button" onClick={again}>Try it again</button></div>}
    {trying ? <p>Asking the gate again…</p> : !d?.changed ? <p>{data.can ? "Change something and save it. Then the gate is asked again with the real decisions of the last days, and you see here which ones would change." : "When somebody changes the rule, it says here which real decisions would change."}</p>
      : !r && !failed && <p>{data.author ? "It has not been tried yet." : "Whoever writes it has not tried it yet."}</p>}
    {r && !trying && <>{r.old && <p className="notice">The rule has changed since this was tried.</p>}
      <p><b>{figures(r)}</b> {many(r.total, "real decision")}, without the customer&apos;s identity.{r.more && " There were more: these are the last ones."}</p>
      {!!r.unknown && <p className="note">A decision cannot be checked when its values have expired, or when the new rule needs a datum that nobody looked at then. Nothing is supposed.</p>}
      {r.few && <p className="notice">There are few decisions: this proves little.{real < r.cases.length && " So there are also invented cases, on the limit of what changes."}</p>}
      {r.cases.length ? <><h3>{r.changes > real ? `A sample of ${real} of the ${r.changes} that change` : "The ones that change, one by one"}</h3>
        <p className="note">{"wanted" in r.cases[0] ? left ? `${left} of ${r.cases.length} still to be classified.` : "All of them are classified." : "Whoever signs sees what the author said of them after saying it too."}</p>
        <ul className="rows">{r.cases.map(c => <li key={c.n} className="stack tight"><Told c={c} />{"wanted" in c && <div className="row tabs"><span>Is it what you wanted?</span>{answer(c, true, "It is what I wanted")}{answer(c, false, "It should not change")}{c.by && <span className="note">{c.by}</span>}</div>}</li>)}</ul></>
        : !r.old && <p>None of them changes.</p>}</>}</section>;
}
