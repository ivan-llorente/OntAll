"use client";
// What can be done in a case: what the answer is based on, every action with what the gate says of it now, the faults and how the case ends.
import { type ReactNode, useRef, useState } from "react";
import type { Desk } from "@/lib/desk";
import { sort } from "@/lib/words";
import { Fold, useAfter } from "@/parts/parts";
import { To } from "@/parts/to";
import { type Ask, type Basis, type Case, type Field, Form, Opener, type Option, pieceName, type Proof, Reports, Secret, type Update, type Values } from "./shared";

const TAG: Record<string, [string, string]> = { denied: ["bad", "Blocked"], to_a_person: ["wait", "Another team"], needs_data: ["", "Needs a datum"] };
const HOW: Record<string, string> = { asked: "wait", authorised: "good", another: "wait", refused: "bad" }, SIGNED: Record<string, string> = { asked: "wait", more: "wait", signed: "good", refused: "bad", expired: "bad" };
type Send = { ask: Ask; update: Update };

/** `turn`: another one each time that something has been done, so that the forms are closed. `reload`: the case as it is now */
export function Doing({ desk, data, ask, update, lit, turn, reload }: { desk: Desk; data: Case; ask: Ask; update: Update; lit: number; turn: number; reload: () => Promise<unknown> }) {
  const [told, setTold] = useState(""), able = useRef<HTMLHeadingElement>(null), after = useAfter();
  const send: Send = { ask, update: (got, said) => { update(got, said); after(() => { if (document.activeElement === document.body) able.current?.focus({ preventScroll: true }); }); } };
  return <>
    <section className="panel"><h2>{data.complaint ? "What applied that day" : "What it is based on"}</h2>{data.basis.length ? data.basis.map(b => <Based key={b.n} b={b} lit={b.n === lit} />) : <p className="note">The chat used no piece in this conversation.</p>}</section>
    <section className="panel"><h2 ref={able} tabIndex={-1}>What you can do</h2><div className="stack doing" key={`asked ${turn}`}><Pending data={data} send={send} /></div><div className="stack doing" key={`able ${turn}`}><Able data={data} send={send} /></div>
      {!!data.services.length && <Fold title="What else the team has"><ul className="rows">{data.services.map(s => <li key={s.card} className="stack tight"><b>{s.name}</b><p>{s.text}</p>{s.hours && <p className="note">{s.hours}</p>}{s.phone && <p className="note">{s.phone}</p>}</li>)}</ul></Fold>}</section>
    <section className="panel"><h2>Something is wrong here</h2><Opener key={turn} name="Report a fault">{leave => <Fault data={data} ask={ask} leave={leave} done={async says => { setTold(says); send.update(await reload(), says); }} />}</Opener><p className="note" role="status">{told}</p>{!!data.reports.length && <Reports all={data.reports} />}</section>
    {data.acts && !data.complaint && <section className="panel"><h2>How it ends</h2><Opener key={turn} name="Close or leave the case">{leave => <Ending desk={desk} data={data} ask={ask} leave={leave} waits={async () => send.update(await reload(), "The case waits for the customer.")} />}</Opener></section>}</>;
}

/** A piece that the answer used, as it was then */
function Based({ b, lit }: { b: Basis; lit: boolean }) {
  const own = b.kind === "data", more = [b.version ? `, version ${b.version}` : "", b.country ? `, ${b.country}` : ""].join(""), changed = b.since !== undefined;
  return <details className={["fold", b.internal && "internal", lit && "lit"].filter(Boolean).join(" ")} data-n={b.n}><summary><span>[{b.n}] {own ? `${b.name}${more}` : `${sort(b.kind)} «${b.name}»${more}`}{b.stopped && " (stopped)"}{changed && " (changed since)"}</span></summary>
    {b.stopped && <p><span className="tag bad">Stopped: do not use it with customers</span></p>}{b.internal && <p><Secret /></p>}{b.steps ? <ol>{b.steps.map((x, n) => <li key={n}>{x}</li>)}</ol> : <p>{b.text}</p>}
    {changed && <p><span className="tag wait">{b.since === null ? "It does not exist any more" : "It has changed since"}</span>{b.since !== null && ` Now it says: ${b.since}`}</p>}{b.never && <p>Never promise: {[b.never].flat().join("; ")}</p>}{!own && <To href={`/content/${b.kind}/${encodeURIComponent(b.card)}`}>Open the {sort(b.kind).toLowerCase()}</To>}</details>;
}

// ---- What a form asks for
const about = (x: Option) => ({ action: x.action, target: x.target });
const begin = (fields: Field[], values: Values = {}) => Object.fromEntries(fields.map(f => [f.name, String(values[f.name] ?? "")]));
const read = (fields: Field[], typed: Record<string, string>): Values => Object.fromEntries(fields.map(f => [f.name, f.number ? typed[f.name] === "" ? null : Number(typed[f.name]) : typed[f.name]]));
/** The data that an action needs. `fixed`: they are those that were authorised, which cannot be others */
const Needs = ({ fields, typed, set, fixed }: { fields: Field[]; typed: Record<string, string>; set: (typed: Record<string, string>) => void; fixed?: boolean }) => fields.map(f => <label key={f.name} className="field">{f.label}{f.money && ", in euros"}
  <input name={f.name} {...(f.number ? { type: "number", min: 0, step: "any" } : { maxLength: 1000 })} readOnly={fixed} value={typed[f.name]} onChange={e => set({ ...typed, [f.name]: e.target.value })} /></label>);
const Text = ({ name, label, rows = 2, max = 500, value, set }: { name: string; label: ReactNode; rows?: number; max?: number; value: string; set: (value: string) => void }) => <label className="field">{label}<textarea name={name} rows={rows} maxLength={max} value={value} onChange={e => set(e.target.value)} /></label>;
const Tick = ({ name, label, on, set, fixed }: { name: string; label: string; on: boolean; set: (on: boolean) => void; fixed?: boolean }) => <label className="check"><input type="checkbox" name={name} checked={on} disabled={fixed} onChange={e => set(e.target.checked)} />{label}</label>;
const Proofs = ({ all, chosen, set }: { all: Proof[]; chosen: string[]; set: (chosen: string[]) => void }) => <fieldset><legend>What proves it?</legend>{all.map(f => { const from = [f.origin, f.at].filter(Boolean).join(", "); return <label key={f.id} className="check">
  <input type="checkbox" name="proof" value={f.id} checked={chosen.includes(f.id)} onChange={e => set(all.map(x => x.id).filter(x => x === f.id ? e.target.checked : chosen.includes(x)))} /><span>{f.text}{from && <>. <span className="note">{from}</span></>}</span></label>; })}</fieldset>;
type Way = { cls?: string; leave?: () => void; children?: ReactNode };

/** Asks a supervisor for what the policy does not allow, with why */
function Reasoned({ x, send, given, ...way }: Way & { x: Option; send: Send; given: () => Values }) {
  const [reason, setReason] = useState("");
  return <Form go="Ask for authorisation" {...way} work={async () => send.update(await send.ask("exception_ask", { ...about(x), parameters: given(), reason }), "It is asked for. A supervisor has to decide.")}>{way.children}<Text name="reason" label="Why it should be done" value={reason} set={setReason} /><p className="note">Another person decides. If they authorise it, it counts for an hour, once, and only for exactly this.</p></Form>;
}
function Asking({ x, values, send, leave }: { x: Option; values?: Values; send: Send; leave: () => void }) {
  const [typed, setTyped] = useState(() => begin(x.fields, values));
  return <Reasoned x={x} send={send} leave={leave} given={() => read(x.fields, typed)}><Needs fields={x.fields} typed={typed} set={setTyped} /></Reasoned>;
}
/** Asks for the second signature, for what nobody may do alone: why, and what proves it */
function Second({ proofs, given, send, ...way }: Way & { proofs: Proof[]; given: () => object; send: Send }) {
  const [reason, setReason] = useState(""), [proof, setProof] = useState<string[]>([]);
  return <Form go="Ask for the second signature" {...way} work={async () => send.update(await send.ask("second_ask", { ...given(), reason, proof }), "It is asked for. Until somebody else signs, nothing runs.")}>{way.children}<Text name="reason" label="Why it should be done" value={reason} set={setReason} /><Proofs all={proofs} chosen={proof} set={setProof} />
    <p className="note">Until somebody else signs, nothing runs. They see what you write only after saying themselves what proves it.</p></Form>;
}
function Signing({ x, send, leave }: { x: Option; send: Send; leave: () => void }) {
  const [typed, setTyped] = useState(() => begin(x.fields)), [phone, setPhone] = useState(false);
  return <Second proofs={x.proofs} send={send} leave={leave} given={() => ({ ...about(x), parameters: read(x.fields, typed), phone })}><Needs fields={x.fields} typed={typed} set={setTyped} /><Tick name="phone" label="The customer has confirmed by phone" on={phone} set={setPhone} /></Second>;
}
function Answering({ r, send, leave }: { r: Case["seconds"][number]; send: Send; leave: () => void }) {
  const [text, setText] = useState(""), [proof, setProof] = useState(r.proof);
  return <Form go="Send it" leave={leave} work={async () => send.update(await send.ask("second_reply", { id: r.id, text, proof }), "It is sent. The time goes on.")}><Text name="text" label="Your answer" rows={3} value={text} set={setText} /><Proofs all={r.proofs.map(({ id, text }) => ({ id, text }))} chosen={proof} set={setProof} /></Form>;
}
/** Prepares a change for the customer to confirm, or does it if they have confirmed it by telephone. What the server says that it lacks is asked for below */
function Preparing({ x, values, send, leave }: { x: Option; values?: Values; send: Send; leave: () => void }) {
  const [typed, setTyped] = useState(() => begin(x.fields, values)), [phone, setPhone] = useState(!x.chat), [lacks, setLacks] = useState<{ proofs?: Proof[]; may_ask?: boolean }>({}), given = () => read(x.fields, typed);
  return <Form go={phone ? "Do it now" : "Prepare the change"} leave={leave} failed={e => setLacks((e.now as typeof lacks) ?? {})}
    work={async () => { setLacks({}); send.update(await send.ask("case_prepare", { ...about(x), parameters: given(), phone }), phone ? "It is written down that they confirmed it by telephone." : "The customer has the card to confirm it."); }}
    under={lacks.may_ask ? <Reasoned cls="stack" x={x} send={send} given={given} /> : lacks.proofs && <Second cls="stack" proofs={lacks.proofs} send={send} given={() => ({ ...about(x), parameters: given(), phone: true })} />}>
    <Needs fields={x.fields} typed={typed} set={setTyped} fixed={!!values} />{x.phone && <Tick name="phone" label="The customer has confirmed by phone" on={phone} set={setPhone} fixed={!x.chat} />}
    <p className="note">{phone ? "It is done as soon as you press. It is noted that you say that they confirmed it." : "The customer gets a card in the chat. Nothing changes until they confirm it."}</p></Form>;
}

/** An action, with what the gate says of it now */
function Can({ x, send }: { x: Option; send: Send }) {
  const stopped = x.rule === "stopped", [tag, name] = stopped ? ["bad", "Stopped"] : TAG[x.result] ?? ["good", "Allowed"], none = !x.chat && !x.phone && !x.sign && !x.prove;
  return <li className="stack tight"><div className="row"><b>{x.name}</b><span className={`tag ${tag}`}>{name}</span></div>{!stopped && <p>{x.says.replace(/^(Allowed|Blocked)\. (?=.)/, "")}</p>}{x.why && <p className="note">{x.why}</p>}{x.policy && <To href={`/content/policy/${encodeURIComponent(x.policy.card)}`}>See the policy</To>}
    {none && x.may_ask && <Opener name="Ask for authorisation">{leave => <Asking x={x} send={send} leave={leave} />}</Opener>}
    {x.prove && <Form cls="stack" go="Ask them to prove who they are" work={async () => send.update(await send.ask("case_prepare", about(x)), "The customer has the question in the chat.")} />}
    {(x.chat || x.phone) && <Opener name="Prepare the change">{leave => <Preparing x={x} send={send} leave={leave} />}</Opener>}{x.sign && <Opener name="Ask for the second signature">{leave => <Signing x={x} send={send} leave={leave} />}</Opener>}</li>;
}
function Able({ data, send }: { data: Case; send: Send }) {
  const list = (all: Option[]) => <ul className="rows">{all.map(x => <Can key={`${x.action}/${x.target}`} x={x} send={send} />)}</ul>, own = data.can.filter(x => x.about), rest = data.can.filter(x => !x.about);
  if (!data.can.length || !data.acts) return <p className="note">{data.known ? data.acts || data.can.length ? "There is no action on what they have." : data.stop : "It is not known who writes, so nothing can be done in anybody's name."}</p>;
  return <>{!!own.length && list(own)}{[...new Set(rest.map(x => x.thing))].map(t => <Fold key={t} title={t}>{list(rest.filter(x => x.thing === t))}</Fold>)}</>;
}

/** What is prepared, and what was asked of others */
function Pending({ data, send }: { data: Case; send: Send }) {
  const line = (r: { name: string; state: string; state_says: string }, tags: Record<string, string>) => <div className="row"><b>{r.name}</b><span className={`tag ${tags[r.state] ?? ""}`}>{r.state_says}</span></div>;
  return <>{!!data.prepared.length && <ul className="rows">{data.prepared.map(a => <li key={a.id} className="stack tight"><p>{a.says} {a.state_says}</p>{data.acts && data.lacks[a.id] && <Opener name="Ask for the second signature" cls="main">{leave => <Second proofs={data.lacks[a.id]} send={send} leave={leave} given={() => ({ prepared: a.id })} />}</Opener>}</li>)}</ul>}
    {!!data.seconds.length && <><h3>Second signatures</h3><ul className="rows">{data.seconds.map(r => <li key={r.id} className="stack tight">{line(r, SIGNED)}<p>{r.says}</p>{r.why && <p className="quote small">{r.why}</p>}{r.asks && <p className="quote small">{r.asks}</p>}{data.acts && r.asks && <Opener name="Answer" cls="main">{leave => <Answering r={r} send={send} leave={leave} />}</Opener>}</li>)}</ul></>}
    {!!data.exceptions.length && <><h3>What you have asked a supervisor</h3><ul className="rows">{data.exceptions.map(r => { const x = data.acts && data.can.find(o => o.action === r.action && o.target === r.target); return <li key={r.id} className="stack tight">{line(r, HOW)}<p>{r.values}</p><p>{r.says}</p>{r.note && <p className="quote small">{r.note}</p>}
      {x && (r.chat || r.phone) && <Opener name="Prepare it" cls="main">{leave => <Preparing x={{ ...x, chat: r.chat, phone: r.phone, fields: r.fields }} values={r.parameters} send={send} leave={leave} />}</Opener>}{x && r.other && <Opener name="Ask for that">{leave => <Asking x={{ ...x, fields: r.fields }} values={r.other} send={send} leave={leave} />}</Opener>}</li>; })}</ul></>}</>;
}

/** Something that is wrong in a piece. It also tells whoever is on call */
function Fault({ data, ask, leave, done }: { data: Case; ask: Ask; leave: () => void; done: (says: string) => Promise<void> }) {
  const pieces = new Map([...data.basis.filter(b => b.kind !== "data"), ...data.can.flatMap(x => x.policy ?? []), ...data.services.map(s => ({ ...s, kind: "service" }))].map(x => [`${x.kind}/${x.card}`, x]));
  const [which, setWhich] = useState([...pieces.keys()][0] ?? ""), [fault, setFault] = useState<string>(), [note, setNote] = useState(""), [harm, setHarm] = useState(false);
  return <Form go="Report it" leave={leave} work={async () => { const x = pieces.get(which)!; await done((await ask("case_report", { kind: x.kind, card: x.card, fault, note, harm })).says); }}>
    <label className="field">About<select name="card" value={which} onChange={e => setWhich(e.target.value)}>{[...pieces].map(([k, x]) => <option key={k} value={k}>{pieceName(x)}</option>)}</select></label>
    <fieldset><legend>What is wrong</legend>{Object.entries(data.wrong).map(([k, name]) => <label key={k} className="check"><input type="radio" name="fault" value={k} checked={fault === k} onChange={() => setFault(k)} />{name}</label>)}</fieldset>
    <Text name="note" label="Note" rows={3} max={1000} value={note} set={setNote} /><Tick name="harm" label="It can do harm now" on={harm} set={setHarm} /><p className="note">It also tells whoever is on call. It changes nothing for customers.</p></Form>;
}

const ENDS = { solved: ["Solved", "What was agreed with the customer", "The chat will know it if they come back."], passed: ["Passed to another team", "What was done", "The other team reads it. Its case begins with everything that there is here."], for_customer: ["Waiting for the customer", "What was agreed with the customer", "The case is still yours, and it opens again when they write."] };
type End = keyof typeof ENDS;
function Ending({ desk, data, ask, leave, waits }: { desk: Desk; data: Case; ask: Ask; leave: () => void; waits: () => Promise<void> }) {
  const [how, setHow] = useState<End>("solved"), [sentence, setSentence] = useState(""), [to, setTo] = useState(""), [, asked, says] = ENDS[how];
  return <Form go="Save it" leave={leave} work={async () => {
    const got = await ask("case_close", { how, sentence, ...(how === "passed" ? { to } : {}) }); if (!got.closed) return waits();
    await desk.visit("/cases"); desk.say(got.number ? `Passed. The new case is ${got.number}.` : "The case is closed.");
  }}><fieldset><legend>How it is</legend>{(Object.keys(ENDS) as End[]).map(k => <label key={k} className="check"><input type="radio" name="how" value={k} checked={k === how} onChange={() => setHow(k)} />{ENDS[k][0]}</label>)}</fieldset>
    {how === "passed" && <label className="field">Which team<select name="to" value={to} onChange={e => setTo(e.target.value)}><option value="" />{data.teams.map(t => <option key={t.id} value={t.id}>{t.name}</option>)}</select></label>}<Text name="sentence" label={asked} rows={3} value={sentence} set={setSentence} /><p className="note">{says}</p></Form>;
}
