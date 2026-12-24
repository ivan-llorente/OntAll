"use client";
// "Ask for a change", in a draft: somebody says what they want and the AI proposes a text. Nothing changes until they press "Use this one".
// The model is only called by a button that says how much it costs.
import { useEffect, useRef, useState } from "react";
import type { Desk, Refused } from "@/lib/desk";
import { and } from "@/lib/words";
import { type Engine, NoModel, price, useAfter, Versus, Wrong } from "@/parts/parts";
import type { At } from "../shared";
import { go } from "./fields";
import type { Writing } from "./writing";

type Request = { id: string; text: string; topic: boolean; countries?: { id: string; name: string }[] };
type Option = { name?: string; expected?: string; why?: string; worse?: string; focus: string; changes: { name: string; before: string[]; after: string[] }[]; gaps: string[]; lost: string[]; facts: { says: string; text: string }[] };
type Proposal = { id: number; kind: "proposal" | "options" | "gap" | "no_change"; apart: boolean; by: string; request: string; topic: boolean; why?: string; stale: boolean; options: Option[] };
type Asked = { can: boolean; requests: Request[]; proposals: Proposal[]; used: string[]; engine: Engine; cost?: number };
const quoted = (x: string) => x.charAt(0).toLowerCase() + x.slice(1);

/** `asked`: the request that the address asks for, of whoever comes from a suggestion */
export function Wish({ w, desk, at, asked }: { w: Writing; desk: Desk; at: At; asked: string | null }) {
  const [data, setData] = useState<Asked | null>(null), [chosen, setChosen] = useState(""), [country, setCountry] = useState(""), [what, setWhat] = useState(""), [busy, setBusy] = useState(false), [error, setError] = useState("");
  const turn = useRef(0), box = useRef<HTMLElement>(null), after = useAfter(), request = data?.requests.find(r => r.id === chosen), input = () => box.current?.querySelector<HTMLElement>("#wish-what");
  function choose(r?: Request) { setChosen(r?.id ?? ""); if (r?.countries) setCountry(r.countries[0].id); }
  async function load() {
    const now = ++turn.current;
    try {
      const got = await desk.call<Asked>("propose_get", { draft: w.id, ...at }); if (now !== turn.current || !desk.alive()) return;
      const wanted = !data && asked && got.requests.find(r => r.id === asked); setData(got);
      if (wanted) { choose(wanted); after(() => { box.current?.scrollIntoView({ block: "start" }); input()?.focus({ preventScroll: true }); }); }
    } catch (e) { if (now === turn.current) setError((e as Error).message); }
  }
  useEffect(() => { const t = setTimeout(load, data ? 700 : 0); return () => clearTimeout(t); }, [w.turn]);
  async function propose() {
    setBusy(true); setError(""); desk.say("Writing a proposal…");
    try {
      if (!await w.ready()) throw new Error("First settle what is above: the last change is not saved.");
      const got = await desk.call<Asked>("propose", { draft: w.id, revision: w.revision(), ...at, request: what, ...(request ? { what: request.id } : {}), ...(request?.countries ? { market: country } : {}) });
      if (!desk.alive()) return;
      turn.current++; setWhat(now => now === what ? "" : now); choose(); setData(got);
      after(() => { const first = box.current?.querySelector<HTMLElement>(".came h3"); first?.focus(); if (first) desk.say(first.textContent ?? ""); });
    } catch (e) { setError((e as Error).message); if ((e as Refused).status === 409) load(); } finally { setBusy(false); }
  }
  if (!data) return <section className="panel wish" id="wish" tabIndex={-1} hidden={!error}><h2>Ask for a change</h2><Wrong>{error}</Wrong></section>;
  const { engine } = data;
  return <section className="panel wish" id="wish" tabIndex={-1} ref={box} hidden={!data.can && !data.used.length}><h2>Ask for a change</h2><p className="note">In your own words. You will see it before it touches anything.</p>
    {data.can && <div className="stack">
      <div className="stack tight"><h3>Suggested requests</h3><div className="tabs" role="group" aria-label="Suggested requests">{data.requests.map(r => <button key={r.id} type="button" id={`wish-${r.id}`} aria-pressed={r.id === chosen} onClick={() => choose(r.id === chosen ? undefined : r)}>{r.countries ? "It is different in…" : r.text}</button>)}</div></div>
      {request?.countries && <label className="field narrow">Country<select value={country} onChange={e => setCountry(e.target.value)}>{request.countries.map(m => <option key={m.id} value={m.id}>{m.name}</option>)}</select></label>}
      <label className="field">In your own words<textarea id="wish-what" rows={2} maxLength={2000} value={what} onChange={e => setWhat(e.target.value)} />
        <small>{!request ? "Say what is wrong or what is missing. You can also choose one of the suggested ones." : request.countries ? "What is different there? If you do not know, leave it empty: a gap is left, and nothing is invented." : request.topic ? "It acts on the description of its topic, which is what the assistant reads to find it. Add something if you want." : "Add something if you want."}</small></label>
      <div className="row"><button type="button" id="wish-go" className="main" disabled={busy || !engine.ready || !request && !what.trim()} onClick={propose}>{busy ? "Writing a proposal…" : "Propose"}</button></div>
      {engine.ready ? <p className="note">One call to {engine.model} with your key: {price(data.cost)}.</p> : <NoModel engine={engine} />}</div>}
    <Wrong>{error}</Wrong>
    <div className="stack came">{data.proposals.map(p => <Proposed key={p.id} p={p} use={async (option, adjust) => { if (await w.act("propose_use", { id: p.id, option, ...(adjust ? { adjust } : {}) })) after(() => go(adjust ? p.options[option].focus : "wish")); }}
      discard={async () => { setError(""); try { await desk.call("propose_discard", { id: p.id }); desk.say("Discarded. Nothing has changed."); await load(); after(() => input()?.focus()); } catch (e) { setError((e as Error).message); } }} />)}</div>
    <div>{data.used.map(x => <p key={x} className="note">{x}.</p>)}</div></section>;
}

function Proposed({ p, use, discard }: { p: Proposal; use: (option: number, adjust: boolean) => void; discard: () => Promise<void> }) {
  const [busy, setBusy] = useState(false), several = p.options.length > 1, one = p.options.length === 1 && p.options[0].name;
  const title = p.apart ? "They are two things. This one you did not ask for" : { proposal: `Proposal${one ? `: ${quoted(one)}` : ""}`, options: "Two options", gap: "A fact is missing", no_change: "I would not change it" }[p.kind];
  const out = <button type="button" className="plain" disabled={busy} onClick={() => { setBusy(true); discard().finally(() => setBusy(false)); }}>{p.kind === "no_change" ? "Close" : several ? "Discard both" : "Discard"}</button>;
  return <div className="boxed stack"><h3 tabIndex={-1}>{title}</h3><p className="note">{p.by} asked: “{p.request}”.{p.topic && " It changes the topic of this article, which all its articles share."}</p>{p.why && <p>{p.why}</p>}
    {p.kind === "options" && <p className="note">The AI does not know which works until you test them.</p>}{p.stale && <p className="notice">This piece has changed since you asked, so the proposal is no longer about this text. Ask again.</p>}
    {p.options.map((o, n) => { const name = o.name || `option ${n + 1}`; return <div key={n} className={several ? "boxed stack" : "stack"}>{several && <h4 className="part">{name}</h4>}{o.expected && <p>{o.expected}</p>}{o.changes.map(c => <div key={c.name} className="stack tight"><h4 className="part">{c.name}</h4><Versus before={c.before} after={c.after} /></div>)}{o.why && <p>{o.why}</p>}
      {o.worse && <p className="note">What could get worse: {quoted(o.worse)}</p>}<Seen o={o} />
      {p.stale ? !several && out : <div className="row"><button type="button" className="main" aria-label={several ? `Use this one: ${name}` : undefined} onClick={() => use(n, false)}>Use this one</button><button type="button" aria-label={several ? `Adjust it: ${name}` : undefined} onClick={() => use(n, true)}>Adjust it</button>{!several && out}</div>}</div>; })}
    {p.kind === "no_change" && <p className="note">You can change it by hand anyway.</p>}{p.options.length !== 1 && <div className="row">{out}</div>}</div>;
}

/** What code has seen in a text of the AI */
const Seen = ({ o }: { o: Option }) => <>{!!o.gaps.length && <p className="notice">I had written {and(o.gaps)} without a source and have replaced {o.gaps.length === 1 ? "it with a gap" : "them with gaps"}.</p>}{!!o.lost.length && <p className="notice">This version no longer says {and(o.lost)}.</p>}
  {!!o.facts.length && <div className="stack tight"><h4>Where each fact comes from</h4><ul>{o.facts.map((f, n) => <li key={n}><b>{f.says}</b>: {f.text}.</li>)}</ul></div>}</>;
