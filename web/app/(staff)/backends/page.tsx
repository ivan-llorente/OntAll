"use client";
// What each backend service publishes of itself, /backends: the cards that come out of it, what people have to say, which product sees each thing and what a new version touches.
import { useState } from "react";
import { Screen } from "@/frame/screen";
import type { Desk } from "@/lib/desk";
import { capital, many, when } from "@/lib/words";
import type { Process } from "@/parts/flow";
import { Choices, Facts, Table, useAct } from "@/parts/parts";
import { To } from "@/parts/to";

type Given = string | { above: number };
type Open = "assistant" | "flows";
type Piece = { id: string; is: string; name: string; says: string; sources: { where: string; sentence: string }[]; products: Open[]; suggested: Open[] };
type Question = { id: string; says: string; why: string; options: { id: string; says: string; amount?: boolean }[]; answer?: Given | null };
type How = "breaks" | "disagrees" | "asks" | "nothing";
type Sdlc = {
  operations: { id: string; how: string; does: string; takes: string[]; answers: string[] }[]; events: { name: string; topic: string; carries: string[] }[]; fields: { name: string; type: string }[];
  terms: { name: string; means: string; technical: boolean }[]; decisions: { file: string; title: string; text: string }[] };
type Service = {
  id: string; name: string; team: string; department: string; version: string; state: "arrived" | "signed" | "replaced"; runs: string; next: string | null; versions: { version: string; state: string }[]; signed_by: string | null; signed_at: string | null;
  pieces: Piece[]; questions: Question[]; missing: string[]; back: { says: string; from: string }[]; flow: string | null; written_by: string[];
  sees: { assistant: { kind: string; id: string; fields: { name: string; says: string }[] }[]; flows: Process | null; sdlc: Sdlc };
  changes: { from: string; cases: number; all: { how: How; says: string; touches: string[] }[] } | null;
  may: { answer: boolean; sign: boolean; wrote: boolean; arrive: boolean } };
type List = { backends: { id: string; name: string }[] };

export default () => <Screen name="backends" load={async (desk): Promise<Service | null> => {
  const asked = new URLSearchParams(location.search), { backends } = await desk.call<List>("backends_list"), one = backends.find(b => b.id === asked.get("service")) ?? backends[0];
  return one ? await desk.call<Service>("backends_get", { backend: one.id, version: asked.get("version") ?? undefined }) : null;
}}>{(desk, first) => first ? <One desk={desk} first={first} /> : <><div className="head"><h1>Backend services</h1></div>
  <div className="empty"><h2>No service of {desk.companyName} publishes its artifacts</h2><p>The invented shop, Tienda Marejada, has one.</p><To className="button" href="/how-it-works/mechanisms/backends">How a service feeds OntAll</To></div></>}</Screen>;

const STATE = { arrived: ["Waits for a signature", "tag wait"], signed: ["Signed: its cards count", "tag good"], replaced: ["Replaced by a later version", "tag"] };
const HOW: Record<How, [string, string]> = { breaks: ["Breaks a step", "tag bad"], disagrees: ["No longer agrees", "tag wait"], asks: ["Asks something new", "tag other"], nothing: ["Touches no card", "tag"] };
const NAMES: Record<Open, string> = { assistant: "OntAll Assistant", flows: "OntAll Flows" };

function One({ desk, first }: { desk: Desk; first: Service }) {
  const [s, setS] = useState(first), act = useAct(() => desk.visit("/backends", { service: s.id }));
  const answers = Object.fromEntries(s.questions.filter(q => q.answer).map(q => [q.id, q.answer!])), products = Object.fromEntries(s.pieces.map(p => [p.id, p.products]));
  const send = (call: string, more = {}) => act.run(async () => setS(await desk.call<Service>(call, { backend: s.id, version: s.version, answers, products, ...more })));
  const open = (all: Record<string, Open[]>) => send("backends_save", { products: { ...products, ...all } });
  const [state, tag] = STATE[s.state], older = s.version !== s.runs, signed = s.versions.find(v => v.state === "signed");
  return <>
    <div className="head"><div><h1>Backend services</h1><p className="note">While a team builds a service, it writes down its words, its domain, its API and its decisions. Here they become cards that somebody signs.</p></div></div>
    <section className="panel">
      <header><h2>{s.name} {s.version}</h2><span className={tag}>{state}</span></header>
      <p>Built by {s.team}. Its cards are of {s.department}. {older ? `The service already runs version ${s.runs}.` : s.state === "arrived" && signed ? `The service already runs this version, and the cards that count are those of ${signed.version}.` : ""} {s.signed_by && `${s.signed_by} signed it, ${when(s.signed_at!)}.`}</p>
      <div className="row">
        {s.versions.length > 1 && <Choices label="Version" all={s.versions.map(v => [v.version, `Version ${v.version}`])} now={s.version} pick={version => desk.visit("/backends", { service: s.id, version })} />}
        {s.flow && <To className="button" href="/flows">Start a case of its flow</To>}
        {s.next && s.may.arrive && <button type="button" disabled={act.busy} onClick={() => act.run(async () => { await desk.call("backends_arrive", { backend: s.id }); await desk.visit("/backends", { service: s.id }); })}>Simulate the next version</button>}
      </div>
    </section>
    {s.changes && <Changes changes={s.changes} />}
    <section className="panel" id="pieces"><header><h2>What comes out of its artifacts</h2>{s.may.answer && <button type="button" disabled={act.busy} onClick={() => open(Object.fromEntries(s.pieces.map(p => [p.id, p.suggested])))}>Open as suggested</button>}</header>
      <p>Code makes these cards, without a model. Each one is closed until somebody opens it to a product.</p>
      <Table cls="pieces" heads={["Card", "Where it comes from", "Who may see it"]} rows={s.pieces.map(p => ({ key: p.id, cells: [
        <><span className="label">{p.is}</span><b>{p.name}</b>{p.says !== p.name && <span className="note">{p.says}</span>}</>,
        <ul className="plain-list">{[...new Set(p.sources.map(x => x.where))].map(w => <li key={w}><code>{w}</code></li>)}</ul>,
        <div className="stack tight">{(["assistant", "flows"] as const).map(x => <label key={x} className="check"><input type="checkbox" aria-label={`${NAMES[x]} may see: ${p.name}`} checked={p.products.includes(x)} disabled={!s.may.answer || act.busy} onChange={e => open({ [p.id]: e.target.checked ? [...p.products, x] : p.products.filter(y => y !== x) })} />{NAMES[x]}</label>)}</div>] }))} />
    </section>
    <section className="panel" id="questions"><h2>What the service does not know</h2>
      <p>It says what can be done. Who decides, when and with which signature is known by whoever does the work.</p>
      <ul className="starts">{s.questions.map(q => <Ask key={`${s.version} ${q.id}`} q={q} still={!s.may.answer || act.busy} say={x => send("backends_save", { answers: { ...answers, [q.id]: x } })} />)}</ul>
    </section>
    <Sees s={s} />
    {!!s.back.length && <section className="panel"><h2>What goes back to {s.team}</h2><p>Gaps that the work of operations has found, for the next version of the service.</p>
      <Table heads={["What is missing", "Found in"]} rows={s.back.map((b, n) => ({ key: n, cells: [b.says, b.from] }))} /></section>}
    {s.state === "arrived" && <section className="panel" id="sign"><h2>Signature</h2>
      {s.missing.length ? <div className="notice"><div className="stack tight"><p>It cannot be signed yet:</p><ul>{s.missing.map(m => <li key={m}>{m}</li>)}</ul></div></div>
        : <p>Nothing is missing. {signed ? `When it is signed, its cards take the place of those of version ${signed.version}.` : "When it is signed, its flow can be started."}</p>}
      {!!s.written_by.length && <p className="note">Prepared by {s.written_by.join(", ")}. Somebody else has to sign it.</p>}
      {s.may.sign ? <div><button type="button" className="main" disabled={act.busy || !!s.missing.length} onClick={() => send("backends_sign")}>Sign these cards</button></div>
        : <p className="note">{s.may.wrote ? "You have prepared it, so you cannot sign it." : `Whoever is responsible for ${s.department} signs it.`}</p>}
    </section>}
    {act.wrong}
  </>;
}

const Changes = ({ changes }: { changes: NonNullable<Service["changes"]> }) => <section className="panel" id="changes"><h2>What this version touches</h2>
  <p>Compared with {changes.from}, which is the one that somebody signed. {changes.cases ? `${many(changes.cases, "case")} of its flow ${changes.cases === 1 ? "is" : "are"} open now.` : "No case of its flow is open now."}</p>
  <Table heads={["What changes", "What it means", "Cards that it touches"]} rows={changes.all.map((c, n) => ({ key: n, cells: [c.says, <span className={HOW[c.how][1]}>{HOW[c.how][0]}</span>, c.touches.join(", ") || "None"] }))} />
</section>;

/** One question. The figure is only sent with its button, so that nothing is saved while somebody writes it */
function Ask({ q, still, say }: { q: Question; still: boolean; say: (x: Given) => Promise<boolean> }) {
  const above = typeof q.answer === "object" && q.answer ? q.answer.above : null, [figure, setFigure] = useState(above === null ? "" : String(above)), [picked, setPicked] = useState<string | null>(null);      // `picked`: until the server has it
  const n = Number(figure), good = figure.trim() !== "" && n > 0, now = picked ?? (above !== null ? "above" : q.answer);
  const save = async (x: Given) => { await say(x); setPicked(null); };
  return <li><fieldset><legend>{q.says}</legend><p className="note">{q.why}</p>
    <div className="row">{q.options.map(o => <label key={o.id} className="check"><input type="radio" name={q.id} disabled={still} checked={now === o.id} onChange={() => { setPicked(o.id); if (!o.amount) save(o.id); }} />{o.says}
      {o.amount && <input className="figure" type="number" min="1" aria-label={`${q.says} ${o.says}`} value={figure} disabled={still} onChange={e => { setFigure(e.target.value); setPicked(o.id); }} />}</label>)}</div>
    {picked === "above" && <div><button type="button" disabled={still || !good} onClick={() => save({ above: n })}>Save the figure</button></div>}
  </fieldset></li>;
}

function Sees({ s }: { s: Service }) {
  const [who, setWho] = useState<Open | "sdlc">("assistant"), { assistant, flows, sdlc } = s.sees;
  return <section className="panel" id="sees"><header><h2>What each product sees</h2><Choices label="Product" all={[["assistant", NAMES.assistant], ["flows", NAMES.flows], ["sdlc", "The SDLC"]]} now={who} pick={setWho} /></header>
    {who === "assistant" && <><p>All that its model would get about this. Code takes out the rest before anything is looked up, so no question can bring it out. In the simulation it is only shown here: customers do not get it.</p>
      {assistant.length ? assistant.map(c => <div key={c.id} className="boxed stack tight"><span className="label">{c.kind}</span><Facts rows={c.fields.map(f => [capital(f.name), f.says])} /></div>) : <p className="note">Nothing is open to it.</p>}</>}
    {who === "flows" && (flows ? <><p>{flows.name}, in {flows.country}. It ends when {flows.goal.join(", and ")}.</p>
      <ol className="steps-of">{flows.steps.map((x, n) => <li key={x.id} className={x.place !== flows.steps[n - 1]?.place ? "new" : undefined}>
        <span className="place">{x.place !== flows.steps[n - 1]?.place ? x.place : <span className="note">or</span>}</span><span className={`by by-${x.actor}`}>{capital(x.actor)}</span>
        <div className="stack tight"><h3>{x.name}</h3><p className="note">{x.effect}</p></div>
        <Facts rows={[["It needs", x.needs.length ? x.needs.map(capital).join(". ") : "Nothing"], ...(x.rules.length ? [["Rules", x.rules.map(r => <p key={r.id}>{r.says}</p>)] as [string, React.ReactNode]] : []), ...(x.proof.startsWith("Only") || x.proof === "Never" ? [] : [["Proof of identity", x.proof] as [string, React.ReactNode]]), ...(x.signature === "Never" ? [] : [["Second signature", x.signature] as [string, React.ReactNode]])]} /></li>)}</ol></>
      : <p className="note">The flow is not open to it, or something that it needs is missing.</p>)}
    {who === "sdlc" && <><p>All that the team wrote. None of this is in the other two.</p>
      <h3>Operations</h3><Table heads={["Operation", "Address", "What it does", "It answers"]} rows={sdlc.operations.map(o => ({ key: o.id, cells: [<code>{o.id}</code>, <code>{o.how}</code>, o.does, o.answers.join(", ")] }))} />
      <h3>Events</h3><Table heads={["Event", "Topic", "It carries"]} rows={sdlc.events.map(e => ({ key: e.name, cells: [<code>{e.name}</code>, <code>{e.topic}</code>, e.carries.join(", ")] }))} />
      <h3>Words</h3><Table heads={["Word", "What it means", "For whom"]} rows={sdlc.terms.map(t => ({ key: t.name, cells: [t.name, t.means, t.technical ? "Only inside the service" : "Everybody"] }))} />
      <h3>Decisions</h3>{sdlc.decisions.map(d => <div key={d.file} className="boxed stack tight"><h4>{d.title}</h4><p className="said-text">{d.text}</p><p className="note">{d.file}</p></div>)}</>}
  </section>;
}
