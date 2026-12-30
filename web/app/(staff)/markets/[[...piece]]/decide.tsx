"use client";
// One piece in one country, when its original changes: the three texts, what to do with the one of the country, and its draft with the test and the signature.
// Only what that country says is written here. The AI is only called by a button that says how much it costs.
import { type ReactNode, useRef, useState } from "react";
import type { Desk } from "@/lib/desk";
import { and, or, when, words } from "@/lib/words";
import { Improve } from "@/parts/improve";
import { Invented } from "@/parts/invented";
import { Crumbs, type Engine, Marked, NoModel, Origin, price, type Source, useAct, useAfter } from "@/parts/parts";
import { Signature } from "@/parts/signature";
import { To } from "@/parts/to";
import { at, content, type Market } from "./shared";

type Condition = { thing: string; how: string; value: string | number | string[]; number?: boolean };
type Text = { field: string; name: string; line?: number; before: string[]; after: string[]; here: string[]; changed: boolean; style?: boolean } & ({ form: "conditions"; value: Condition[] } | { form: "list" | "text"; value: string } | { form?: null; value?: undefined });
type Signs = Record<"change" | "stricter" | "adopt" | "not_here", string[][]>;
type Draft = { id: number; by?: string; written?: boolean; revision: number; state: string };
export type Decision = Market & {
  kind: string; name: string; state: "none" | "draft" | "pending" | "same"; own: boolean; figures: boolean; exists: boolean; decides: boolean; version: number; since?: string; original?: { id: number; title: string }; others: Draft[]; draft?: Draft; texts: Text[];
  source: { text: string | null; own: Source[] }; signs: Signs; loses: string[]; silence: string; combine: { can: boolean; cost?: number; engine: Engine }; keep: boolean; adopt: boolean; needs_own: boolean; countries: { id: string; name: string; state: string; says: string }[] };
type Proposal = { proposal: number; texts: { field: string; line?: number; text: string }[]; why?: string; lost: string[]; facts: { says: string; text: string }[] };
/** What is being written: the boxes of each text, in the order of `texts`, and the source */
type Written = { boxes: string[][]; source: string };
type Piece = { kind: string; card: string; market: string; original?: number };
type Ask = "adopt" | "not_here";

const HOW: Record<string, string> = { "<=": "at most", ">=": "at least", "=": "is", "!=": "is not", in: "is one of" };
const SAVED = "Saved in a draft. Customers do not get it until somebody signs.";
const signs = (names: string[][] = []) => names.length ? names.map(x => x.length ? or(x) : "nobody can now").join(", and then ") : "nobody";
const begin = (d: Decision): Written => ({ source: d.source.text ?? "", boxes: d.texts.map(t => t.form === "conditions" ? t.value.map(c => Array.isArray(c.value) ? c.value.join(", ") : String(c.value)) : t.form ? [t.value] : []) });
const given = (t: Text, boxes: string[]) => t.form === "conditions" ? { field: t.field, numbers: t.value.map((c, n) => c.number && boxes[n] !== "" ? Number(boxes[n]) : null) } : { field: t.field, line: t.line, text: boxes[0] };
const Notice = ({ children }: { children: ReactNode }) => <div className="notice"><p>{children}</p></div>;

export function Decide({ desk, piece, first }: { desk: Desk; piece: Piece; first: Decision }) {
  const [data, setData] = useState(first), [written, setWritten] = useState(() => begin(first)), [proposal, setProposal] = useState<Proposal | null>(null), [ask, setAsk] = useState<Ask | null>(null), [doing, setDoing] = useState(""), [unsaved, setUnsaved] = useState(false), [turn, setTurn] = useState(0);
  const now = useRef(data), heading = useRef<HTMLHeadingElement>(null), work = useRef<HTMLElement>(null), after = useAfter(), act = useAct(() => again());
  const { country: c, market, draft } = data, me = { kind: piece.kind, id: piece.card }, rule = piece.kind === "policy", dirty = JSON.stringify(written) !== JSON.stringify(begin(data));

  /** How it is now. What was being written is left */
  async function again(got?: Decision, proposed: Proposal | null = null) {
    const next = got ?? await desk.call<Decision>("market_get", piece); if (!desk.alive()) return;
    const boxes = begin(next); if (proposed) boxes.boxes = boxes.boxes.map((x, n) => { const t = next.texts[n], text = proposed.texts.find(p => p.field === t.field && p.line === t.line); return t.form && t.form !== "conditions" && text ? [text.text] : x; });
    now.current = next; setData(next); setWritten(boxes); setProposal(proposed); setAsk(null); setUnsaved(false); setTurn(n => n + 1);
  }
  async function run(name: string, job: () => Promise<unknown>) {
    setDoing(name); setUnsaved(false);
    if (!await act.run(job)) after(() => work.current?.querySelector(".wrong")?.scrollIntoView({ block: "nearest" }));
    setDoing("");
  }
  const save = (what: string, more: object = {}) => run(what, async () => {
    const got = await desk.call<Decision>("market_save", { ...piece, do: what, version: data.version, revision: draft?.revision ?? 0, ...more });
    await again(got); desk.say(SAVED); after(() => document.getElementById("signature")?.scrollIntoView({ block: "start" }));
  });
  const combine = () => run("combine", async () => {
    const got = await desk.call<Proposal>("market_combine", { ...piece, version: data.version }); if (!desk.alive()) return;
    await again(undefined, got); desk.say(`A text for ${c}. Read it before you save it.`); after(() => work.current?.querySelector<HTMLElement>(".field textarea, fieldset input")?.focus());
  });
  const keep = () => run("keep", async () => { await again(await desk.call("market_keep", { ...piece, version: data.version })); desk.say("Noted. Nothing changes for customers."); heading.current?.focus(); });
  const leave = () => { const from = ask; setAsk(null); after(() => document.getElementById(`market-${from}`)?.focus()); };
  const put = (n: number, k: number, value: string) => setWritten(w => ({ ...w, boxes: w.boxes.map((x, i) => i === n ? x.map((y, j) => j === k ? value : y) : x) }));

  function field(t: Text, n: number) {
    if (!t.form) return null;
    if (t.form === "conditions") return <fieldset key={n}><legend>{t.name}</legend>{t.value.map((x, k) => <label key={k} className="field narrow">{words(x.thing).replace(".", ": ")} {HOW[x.how] ?? x.how}
      {x.number ? <input type="number" min={0} step="any" value={written.boxes[n][k]} onChange={e => put(n, k, e.target.value)} /> : <input readOnly value={written.boxes[n][k]} />}</label>)}</fieldset>;
    return <label key={n} className="field">{t.name}<textarea id={`market-${n}`} rows={t.line ? 1 : 4} maxLength={10000} value={written.boxes[n][0]} onChange={e => put(n, 0, e.target.value)} />{t.form === "list" && <small>One on each line.</small>}</label>;
  }
  const sure = (what: Ask, text: string, more?: ReactNode) => <div key={what} className="notice"><div className="stack"><p>{text}</p>{more}
    <div className="row"><button type="button" autoFocus className={what === "adopt" ? "main" : "danger"} disabled={act.busy} onClick={() => save(what)}>{doing === what ? "Saving…" : "Put it in a draft"}</button><button type="button" disabled={act.busy} onClick={leave}>Leave it</button></div></div></div>;

  function deciding() {
    const { engine, can, cost } = data.combine, forms = data.texts.some(t => t.form), texts = () => data.texts.flatMap((t, n) => t.form ? [given(t, written.boxes[n])] : []);
    return <><h2>{rule ? `The rule in ${c}` : `Proposal for ${c}`}</h2>
      {(can || data.keep || data.adopt) && <div className="row">
        {can && <button type="button" id="market-combine" disabled={act.busy || !engine.ready} onClick={combine}>{doing === "combine" ? "Combining…" : `Combine · ${price(cost)}`}</button>}
        {data.keep && <button type="button" disabled={act.busy} onClick={keep}>{doing === "keep" ? "Saving…" : `Keep ${c}'s`}</button>}
        {data.adopt && <button type="button" id="market-adopt" disabled={act.busy} onClick={() => setAsk("adopt")}>Adopt the original</button>}</div>}
      {can && (engine.ready ? <p className="note">Combine puts {c}'s figures in the new wording. It is one call to {engine.model} with your key, and you read it before it is saved.</p> : <NoModel engine={engine} />)}
      {data.needs_own && <p className="note">Here each country needs its own text, so the original cannot be adopted.</p>}
      {ask === "adopt" ? sure("adopt", `${c}'s own text is deleted (${and(data.loses.map(x => x.toLowerCase()))}), and it says what the rest say.${data.original ? " If this is published before the original changes, customers get the original of today: publish both together." : ""} ${signs(data.signs.adopt)} will sign.`)
        : ask && sure("not_here", `The piece stops existing in ${c}. It is high risk. ${signs(data.signs.not_here)} will sign.`, <><h4>What a customer who asks will hear</h4><p>{data.silence}</p></>)}
      {proposal && <div className="notice"><div className="stack"><p>The AI proposes this text. Nothing is saved yet.{proposal.why && ` ${proposal.why}`}</p>{!!proposal.lost.length && <p>It no longer says {and(proposal.lost)}.</p>}
        {!!proposal.facts.length && <ul>{proposal.facts.map((f, n) => <li key={n}><b>{f.says}</b>: {f.text}.</li>)}</ul>}</div></div>}
      {data.texts.map(field)}
      {data.texts.map((t, n) => !t.form && <p key={n} className="note">{t.name} is not written here: <To href={content(me)} more={{ market }}>change it in a draft</To>.</p>)}
      {forms ? <>
        {data.source.text !== null ? <label className="field">Source for {c}<input maxLength={2000} value={written.source} onChange={e => setWritten({ ...written, source: e.target.value })} /><small>An address, or the name of a document. What only this country says needs its own.</small></label>
          : <div className="stack tight"><h4>Source for {c}</h4><Origin sources={data.source.own} /></div>}
        <p>{rule ? `If it is stricter than now and than in the rest, ${signs(data.signs.stricter)} will sign. If it is not, or the program cannot tell, ${signs(data.signs.change)} will.` : data.signs.change && `As you have written it, ${signs(data.signs.change)} will sign.`}</p>
        {["in_review", "scheduled"].includes(draft?.state ?? "") && <p className="notice">Your draft is waiting for a signature or to be published. If you change something, that is withdrawn.</p>}
        <div className="row"><button type="button" id="market-save" className="main" disabled={act.busy || !dirty} onClick={() => save("change", { texts: texts(), ...(data.source.text !== null ? { source: written.source } : {}), ...(proposal ? { proposal: proposal.proposal } : {}) })}>{doing === "change" ? "Saving…" : draft?.written ? "Save the changes" : "Save as a draft"}</button></div></>
        : <p>{c} takes the original.</p>}
      {act.wrong}{unsaved && <p className="wrong" role="alert">Save what you have written first.</p>}
      {!rule && <div className="row"><button type="button" id="market-not_here" disabled={act.busy} onClick={() => setAsk("not_here")}>Do not offer it here</button></div>}</>;
  }

  const title = data.state === "none" ? `“${data.name}” does not exist in ${c}` : `“${data.name}” in ${c}${data.state === "draft" ? ": the original is going to change" : data.state === "pending" ? ": the original has changed" : ""}`;
  const says = data.state === "none" ? "Customers of this country do not get it." : !data.own ? `${c} takes the original.` : `${c} has its own ${data.figures ? "figures" : "text"}. ${["draft", "pending"].includes(data.state) ? `The new original does not overwrite ${data.figures ? "them" : "it"}: you decide what is adopted.` : "The original has not changed since somebody looked at it."}`;
  return <>
    <div><Crumbs><To href="/content">Content</To><To href="/markets" more={{ market }}>Countries</To></Crumbs>
      <div className="head"><div><h1 ref={heading} tabIndex={-1}>{title}</h1><p className="note">{says}</p></div>
        <div className="row">{rule && data.state !== "none" && <To className="button" href={`/policies/${encodeURIComponent(piece.card)}`} more={{ market }}>Add a requirement</To>}<To className="button" href={content(me)} more={{ market }}>See it in Content</To></div></div></div>
    {(data.since || data.original || !!data.others.length) && <div className="stack">{data.since && <p className="note">It changed {when(data.since)}.</p>}
      {data.original && <Notice>The change of the original waits to be published: <To href={`/reviews/${data.original.id}`}>{data.original.title}</To>. You can prepare yours now and publish both at once.</Notice>}
      {data.others.map(d => <Notice key={d.id}>{d.by || "Somebody"} also has a draft with what {c} says: <To href={`/drafts/${d.id}`}>draft {d.id}</To>.</Notice>)}</div>}
    {!!data.texts.length && (data.own || data.state === "draft") && <section className="panel"><h2>{data.texts.some(t => t.changed) ? "Three texts" : "Two texts"}</h2>{data.texts.map((t, n) => <Three key={n} t={t} data={data} />)}</section>}
    {data.decides ? <section className="panel" ref={work}>{deciding()}</section> : data.exists && <section className="panel"><h2>The decision</h2><p>{data.who.length ? `Only whoever reviews ${c} decides: ${or(data.who)}.` : `Nobody reviews ${c} now. Ask the access administrator.`}</p></section>}
    {draft?.written && <Drafted key={draft.id} desk={desk} data={data} turn={turn} revision={() => now.current.draft?.revision ?? 0} again={again} ready={async () => { setUnsaved(dirty); return !dirty; }} />}
    <section className="panel"><h2>{Object.keys(data.markets).length > 1 ? "Every country" : "The country"}</h2>
      <ul className="rows">{data.countries.map(x => <li key={x.id} className="row"><b>{x.name}</b><span className={x.state === "own" ? "tag other" : x.state === "none" ? "tag bad" : "tag"}>{x.says}</span>{x.id === market ? <span className="note">This one</span> : x.state === "own" && <To href={at(me)} more={{ market: x.id }}>See {x.name}</To>}</li>)}</ul>
      <p className="note">The country comes from the contract, not from the language. Somebody who writes in German with a Spanish contract gets Spain's answer.</p></section>
  </>;
}

/** The original before and after, and what the country says. Only two, if the original does not change */
function Three({ t, data }: { t: Text; data: Decision }) {
  const soon = data.state === "draft", changed = soon || data.state === "pending", column = (name: string, all: string[], tag: "ins" | "del" | "mark" = "del") => <div><h4>{name}</h4><Marked all={all} tag={tag} /></div>;
  return <div className="stack tight"><h3>{t.name}</h3>{t.style ? <p><span className="tag">Only the wording changes</span></p> : changed && !t.changed && <p className="note">The original does not change here.</p>}
    {!changed ? <div className="versus">{column("The original", [t.before.join("")])}{column(data.country, t.here, "mark")}</div>
      : <div className="versus three">{column(soon ? "The original, published" : "The original before", t.before)}{column(soon ? "The original, proposed" : "The original now", t.after, "ins")}{column(`${data.country}, published`, t.here, "mark")}</div>}</div>;
}

/** The draft, once there is one: its test and its signature */
function Drafted({ desk, data, turn, revision, again, ready }: { desk: Desk; data: Decision; turn: number; revision: () => number; again: () => Promise<unknown>; ready: () => Promise<boolean> }) {
  const [seen, setSeen] = useState(0), [tries, setTries] = useState(0), act = useAct(), { id } = data.draft!;
  return <div className="stack wide"><Notice>It is in a draft, and customers do not get it yet. <To href={`/drafts/${id}`}>See the draft</To></Notice>
    {data.original && <p className="note">The test uses the original that is published today, not the proposed one.</p>}
    <Invented desk={desk} id={id} changed={`${turn}/${tries}`} ready={ready} revision={revision} painted={() => setSeen(n => n + 1)} />
    <Improve desk={desk} id={id} title={`What the chat would answer in ${data.country}`} changed={turn} ready={ready} revision={revision} painted={() => setSeen(n => n + 1)} act={(name, args) => act.run(async () => { await desk.call(`draft_${name}`, { id, revision: revision(), ...args }); await again(); })} />{act.wrong}
    <Signature desk={desk} id={id} changed={`${turn}/${seen}`} ready={ready} revision={revision} here={again} tries={() => setTries(n => n + 1)} /></div>;
}
