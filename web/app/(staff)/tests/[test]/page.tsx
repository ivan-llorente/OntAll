"use client";
// One test, to correct it: /tests/<id>, with ?experiment= if it comes from a failure.
// Correcting a test is the easiest way of turning a failure into a pass, so the page puts in front what it would accept, and the saved replies that change. The server checks it all again.
import { type ReactNode, useRef, useState } from "react";
import { Screen, useRest } from "@/frame/screen";
import type { Desk } from "@/lib/desk";
import { capital, many, or, when } from "@/lib/words";
import { type Engine, Fold, Table, useAct, useAfter, Wrong } from "@/parts/parts";
import { To } from "@/parts/to";
import { type Body, bodyOf, Conditions, Examples, examplesOf, rowsOf, type Unit, withOne } from "../form";
import { Accepts, Marks, NEEDS, Panel, Propose, SETS, STATE, type State, Trail, type Tried, useTry, Written } from "../shared";

const CHANGES = { form: "Correction of the form", fact: "Correction of the fact", new: "New question", withdrawal: "Withdrawal" };
type Change = keyof typeof CHANGES;
type Reply = { id: number; reply?: string; why: string[]; experiment: number; at: string; attempt: number };
type Replies = { right: Reply[]; wrong: Reply[]; checked: number };
type Waiting = { version: number; changes: Change; by: string; at: string; why?: string; source?: string; says: string[]; examples: { text: string; good: boolean; passes: boolean; right: boolean }[]; replies: Replies; can: boolean; who: string[]; mine: boolean };
type Marking = { critical?: string; agreed: boolean; reserved: boolean; reasons: Record<string, string>; can: boolean };
type Data = {
  asked: string; kind: keyof typeof SETS; state: State; market?: string; language: string; languages: Record<string, string>; version: number; quality: boolean; may: Record<"form" | "fact" | "question", boolean>; waits?: Waiting; marks: Marking; saved?: string;
  card?: { kind?: string; id: string; name: string; text: string | null; department?: string }; says: string[]; today: [string, string[]][]; units: Unit[]; conditions: Body; examples: { text: string; good: boolean }[]; engine: Engine; price?: number; began?: { passes: boolean }; drafting?: string;
  past: { version: number; changes: string; state: State; by: string; signed_by?: string; answer?: string; why?: string; source?: string; at: string }[] };
type Try = Tried & { replies: Replies; same: boolean; began?: { passes: boolean; only_words?: boolean; why: string[] }; changes: Change; allowed: boolean; another: boolean; who: string[] };
type Send = (name: string, body: object, done: (got: Data) => string) => Promise<unknown>;

const people = (who: string[]) => who.length ? or(who) : "Nobody can accept it now: whoever could has written it or is in a draft of the topic";
const replies = (n: number) => `${n.toLocaleString("en-GB")} saved ${n === 1 ? "reply" : "replies"}`;

export default function Page() {
  const item = useRest()[0];
  return <Screen name="tests" exact={false} load={async desk => { const asked = new URLSearchParams(location.search).get("experiment") ?? "", key = { item, experiment: /^\d{1,9}$/.test(asked) ? Number(asked) : 0 }; return { key, data: await desk.call<Data>("test_get", key) }; }}>{(desk, got) => <One desk={desk} key_={got.key} first={got.data} />}</Screen>;
}

function One({ desk, key_, first }: { desk: Desk; key_: { item: string; experiment: number }; first: Data }) {
  const [d, setData] = useState(first), [turn, setTurn] = useState(0), [saved, setSaved] = useState(""), heads = useRef<HTMLDivElement>(null), box = useRef<HTMLDivElement>(null), after = useAfter();
  const take = (got: Data, text = "") => { setData(got); setSaved(text); setTurn(n => n + 1); }, act = useAct(async () => { take(await desk.call<Data>("test_get", key_)); act.clear(); });
  async function sending(work: () => Promise<Data>, done: (got: Data) => string) {
    if (!await act.run(async () => { const got = await work(); if (!desk.alive()) return; const text = done(got); take(got, text); desk.say(text); after(() => heads.current?.scrollIntoView({ block: "center" })); })) after(() => box.current?.scrollIntoView({ block: "center" }));
  }
  const send: Send = (name, body, done) => sending(() => desk.call<Data>(name, { ...key_, ...body }), done);
  const can = d.may.form || d.may.fact, editing = d.state === "active" && can && (!d.waits || d.waits.mine), given = { desk, d, send, busy: act.busy };
  return <><Trail><To href="/tests">Tests</To>{!!key_.experiment && <To href={`/experiments/${key_.experiment}`}>Experiment {key_.experiment}</To>}</Trail>
    <div className="head" ref={heads}><div><h1>{editing ? "Correct the test without giving the pass away" : "The test"}</h1><p className="quote">{d.asked}</p><p className="row"><span className={STATE[d.state][1]}>{STATE[d.state][0]}</span><span className="note">{[SETS[d.kind], d.market, d.languages[d.language]].filter(Boolean).join(", ")}</span><Marks t={d.marks} reasons={d.marks.reasons} /></p></div></div>
    <div ref={box} hidden={!act.failed}>{act.wrong}</div>
    <div className="stack wide" key={turn}>{saved && <p className="notice good">{saved}</p>}{d.waits && <Waits {...given} w={d.waits} />}
      <Panel title={editing ? "What is wrong with the test" : "What the test has today"}><Parts {...given} item={key_.item} /></Panel>
      {editing ? <Edit {...given} key_={key_} /> : <p className="notice">{closed(d, can)}</p>}
      {d.marks.can && <Marking m={d.marks} busy={act.busy} save={more => sending(async () => { await desk.call("item_mark", { id: key_.item, ...more }); return desk.call<Data>("test_get", key_); }, () => "The marks are saved.")} />}
      <section className="panel"><Fold title={`Its versions (${d.past.length})`}><Table heads={["Version", "State", "Who wrote it", "Who answered", "Why", "When"]} rows={d.past.map(p => ({ key: p.version, cells: [<>Version {p.version}<span className="note block">{CHANGES[p.changes as Change] ?? "From the files"}</span></>, <span key="state" className={STATE[p.state][1]}>{p.state === "active" && p.version !== d.version ? "Earlier" : STATE[p.state][0]}</span>,
        p.by === "load.py" ? "The files" : p.by, p.signed_by && `${p.signed_by}${p.answer ? `: “${p.answer}”` : ""}`, [p.why, p.source && `Source: ${p.source}`].filter(Boolean).join(" "), when(p.at)] }))} /></Fold></section></div></>;
}
type Given = { desk: Desk; d: Data; send: Send; busy: boolean };

/** Why this person cannot write here */
const closed = (d: Data, can: boolean) => d.state === "retired" ? "This question was withdrawn. It does not run any more, and the experiments where it ran still show it." : d.state === "refused" || d.state === "dropped" ? "This question was never accepted, so it does not run."
  : d.state === "proposed" ? "This question does not run until somebody else accepts it." : d.kind !== "questions" ? "This test is checked by what the assistant does, not by what it says, so there is no form to write here. It can be withdrawn."
  : can ? "Somebody has already written a change of this test, and it waits to be accepted." : `Only ${d.quality ? "Quality" : "an owner of the piece"} can change how a test is written, and only an owner of the piece can change the fact.`;

/** What there is today, and who can change each part */
function Parts({ d, send, busy, item }: Given & { item: string }) {
  const [open, setOpen] = useState(false), [why, setWhy] = useState(""), c = d.card, quality = d.quality ? "Quality" : "An owner of the piece";
  const retire = () => send("test_retire", { version: d.version, why }, r => r.saved === "now" ? "Withdrawn. It does not run any more, and earlier runs still show it. You can write another one." : "It waits until somebody else accepts it.");
  return <Table cls="parts" heads={["Part", "What it has today", "Who can change it"]} rows={[
    { key: "form", cells: ["The form", d.says.length ? <Accepts says={d.says} /> : <p>{d.today.length ? d.today.map(([name, values]) => `${name}: ${values.join(", ")}`).join(". ") : "It checks only which topic opens, not what is said."}</p>, quality] },
    { key: "fact", cells: ["The fact", !c ? <p>Nobody has written the answer: the assistant has to say that it does not know.</p> : <div className="stack tight">{c.kind && c.text !== null ? <To href={`/content/${c.kind}/${encodeURIComponent(c.id)}`}>{c.name}</To> : <p>{capital(c.name)} is not in what customers get now.</p>}{c.text && <p className="said-text">{c.text}</p>}</div>, c?.department ? `An owner of ${c.department}, with the source` : "Nobody: it has no card"] },
    { key: "question", cells: ["The question", <div key="question" className="stack tight"><p>{d.asked}</p>{d.may.question && !(d.waits && !d.waits.mine) && <><div className="row"><button type="button" aria-expanded={open} onClick={() => setOpen(!open)}>Withdraw the question</button><To className="button plain" href="/tests/new" more={{ item }}>Write a new question from this one</To></div>
      {open && <div className="stack boxed"><p className="note">For a question that is ambiguous. It is withdrawn and another one is written.</p><Written label="Why it is withdrawn" value={why} set={setWhy} focus /><div className="row"><button type="button" className="main" disabled={busy} onClick={retire}>Withdraw it</button></div></div>}</>}</div>, `${quality}: it is withdrawn and another is written`] }]} />;
}

/** What waits for somebody to accept it */
function Waits({ d, w, send, busy }: Given & { w: Waiting }) {
  const [why, setWhy] = useState("");
  return <section className="panel boxed waits"><h2>{CHANGES[w.changes]}, waiting to be accepted</h2><p>By {w.by}, {when(w.at)}.{w.why && ` “${w.why}”`}</p>{w.source && <p>Source of the new fact: {w.source}</p>}
    {w.changes !== "withdrawal" && <><h3>The form it would have</h3><Accepts says={w.says} /><h3>What it must accept and refuse</h3><ol className="attempts">{w.examples.map((x, n) => <li key={n}><span className={`tag ${x.right ? "good" : "bad"}`}>{x.passes ? "Passes" : "Fails"}</span><div className="stack tight"><p className="said-text">{x.text}</p><p className="note">{x.good ? "It must pass." : "It must fail."}</p></div></li>)}</ol></>}
    <Moved all={w.replies} />
    {w.can ? <><Written label="Why, if you do not accept it" value={why} set={setWhy} /><div className="row"><button type="button" className="main" disabled={busy} onClick={() => send("test_sign", { version: w.version, decision: "accept" }, () => "Accepted. The content has not changed, and earlier runs keep the test they used.")}>Accept it</button>
        <button type="button" disabled={busy} onClick={() => send("test_sign", { version: w.version, decision: "refuse", why }, () => "Not accepted. Whoever wrote it will see why.")}>Do not accept it</button></div></>
      : <p className="note">{w.who.length ? `${or(w.who)} can accept it.` : `${people([])}.`}</p>}
    {w.mine && <div className="row"><button type="button" disabled={busy} onClick={() => send("test_sign", { version: w.version, decision: "take_back" }, () => "Taken back. The test stays as it was.")}>Take it back</button></div>}</section>;
}

/** The saved replies that change. `pick`: a button for each one */
const Moved = ({ all, pick }: { all: Replies; pick?: (r: Reply, right: boolean) => ReactNode }) => <>{([[all.right, true], [all.wrong, false]] as const).map(([rows, right]) => !!rows.length && <div key={String(right)} className="stack"><h3>{replies(rows.length)} {rows.length === 1 ? "changes" : "change"} from {right ? "wrong to right" : "right to wrong"}</h3>
  <ol className="attempts moved">{rows.map(r => <li key={r.id}><span className={`tag ${right ? "good" : "bad"}`}>{right ? "Now right" : "Now wrong"}</span><div className="stack tight"><p className="said-text">{r.reply || "(no text)"}</p><p className="note">{right ? "It did not pass" : "It would not pass"}: {r.why.join(" ")}</p>
    <div className="row"><To href={`/experiments/${r.experiment}`}>Experiment {r.experiment}</To><span className="note">{when(r.at)}{r.attempt > 1 && `, repetition ${r.attempt - 1}`}</span>{pick?.(r, right)}</div></div></li>)}</ol></div>)}</>;

/** The new form, tried as it is written */
function Edit({ desk, d, send, busy, key_ }: Given & { key_: { item: string; experiment: number } }) {
  const [rows, setRows] = useState(() => rowsOf(d.conditions, d.units)), [list, setList] = useState(() => examplesOf(d.examples)), [why, setWhy] = useState(""), [source, setSource] = useState(""), [picking, setPicking] = useState(""), examples = useRef<HTMLDivElement>(null), saved = useRef<HTMLDivElement>(null), after = useAfter();
  const body = { ...key_, body: bodyOf(rows), examples: list.map(({ text, good }) => ({ text, good })) }, now = JSON.stringify(body), { last: x, failed, fresh } = useTry<Try>(desk, body), n = x ? x.replies.right.length + x.replies.wrong.length : 0;
  const save = () => send("test_save", { ...body, version: d.version, why, source, read: [...x!.replies.right, ...x!.replies.wrong].map(r => r.id) }, r => r.saved === "now" ? "Saved. The content has not changed, and earlier runs keep the test they used." : `It waits until somebody else accepts it${r.waits?.who.length ? `: ${or(r.waits.who)}` : ""}. Until then, the test is the one that there was.`);
  const pick = (r: Reply, right: boolean) => <button type="button" className="pick" onClick={() => { setPicking(""); setList(all => withOne(all, r.reply ?? "", !right)); desk.say("Added to the examples. Correct the form until it says what it should."); after(() => examples.current?.scrollIntoView()); }}>{right ? "This one is wrong: add it as a bad example" : "This one is correct: add it as a good example"}</button>;
  return <>
    <Panel title="New form"><Conditions units={d.units} rows={rows} set={setRows} />{d.may.form && <Propose desk={desk} engine={d.engine} cost={d.price} body={body} then={got => setRows(rowsOf(got, d.units))} />}
      <Wrong>{failed?.field !== "examples" && failed?.message}</Wrong><h3>What it does</h3><div className="stack" aria-live="polite">{x && <Accepts says={x.says} />}</div></Panel>
    <Panel title="Before saving"><p className="note">{NEEDS}</p><div ref={examples}><Examples rows={list} set={setList} told={x?.examples ?? []} made={x?.more ?? []} /></div><Wrong>{failed?.field === "examples" && failed.message}</Wrong></Panel>
    <Panel title="The saved replies">{x?.began && (!x.began.passes ? <p className="notice">The reply that began all this {x.began.only_words ? "does not pass with this form either" : "still does not pass"}: {x.began.why.join("; ")}.</p> : !d.began!.passes && <p className="note">The reply that began all this passes with this form.</p>)}
      <div className="stack" ref={saved}>{x && (n ? <><p>Read them before saving. It is the only way to know that no error has slipped in.</p><Moved all={x.replies} pick={picking === now ? pick : undefined} /></>
        : <p className="note">{x.replies.checked ? `None of the last ${replies(x.replies.checked)} of this question ${x.same ? "changes: the form is the same" : "changes"}.` : "There are no saved replies of this question to check."}</p>)}</div></Panel>
    <Panel title="Save"><Written label="What was wrong with the test" value={why} set={setWhy} />{x?.changes === "fact" && <Written label="Where the new fact comes from" value={source} set={setSource} />}
      {x && <div className="stack">{x.changes === "fact" ? <p className="notice">This changes the fact that the test asks for, not only how it looks for it. {x.allowed ? "It needs the source, and somebody else has to accept it." : "Only an owner of the piece can do it, with the source."}</p>
          : !x.allowed && <p className="notice">Only {d.quality ? "Quality" : "an owner of the piece"} can change how a test is written. You can change the fact, with its source.</p>}
        {x.allowed && x.another && <p className="notice">{d.drafting && x.changes !== "fact" && `You have taken part in the draft “${d.drafting}”, which is about this topic, so you cannot be the only one to correct its test. `}{x.who.length ? `It will wait until ${or(x.who)} accepts it.` : `${people([])}.`}</p>}
        {x.stops && <p className="note">{x.stops}</p>}</div>}
      <div className="row"><button type="button" className="main" disabled={busy || !fresh || !!x?.stops || !x?.allowed} onClick={save}>{n ? "They are correct, save" : "Save"}</button>{!!n && <button type="button" disabled={busy || !fresh} onClick={() => { setPicking(now); after(() => saved.current?.querySelector<HTMLElement>(".pick")?.focus()); }}>One is wrong</button>}</div>
      <p className="note">Nobody can mark a result as right. Saving changes what the test looks for from now on, and nothing else.</p></Panel></>;
}

/** Critical and reserved */
function Marking({ m, busy, save }: { m: Marking; busy: boolean; save: (more: object) => unknown }) {
  const [critical, setCritical] = useState(m.critical ?? ""), [reserved, setReserved] = useState(m.reserved), other = critical !== (m.critical ?? ""), kept = reserved !== m.reserved;
  return <Panel title="Before signing a change"><p className="note">If a critical question gets worse, the change cannot be signed. A reserved one is read only by Quality and Risk, so that nobody writes only to pass it.</p>{m.critical && !m.agreed && <p className="notice">It is proposed as critical, and it counts when an owner reviews the list.</p>}
    <label className="field narrow">Critical<select value={critical} onChange={e => setCritical(e.target.value)}><option value="">Not critical</option>{Object.entries(m.reasons).map(([k, name]) => <option key={k} value={k}>{name}</option>)}</select></label>
    <label className="check"><input type="checkbox" checked={reserved} onChange={e => setReserved(e.target.checked)} />Reserved</label>
    <div className="row"><button type="button" disabled={busy || !other && !kept} onClick={() => save({ ...(other ? { critical: critical || null } : {}), ...(kept ? { reserved } : {}) })}>Save the marks</button></div></Panel>;
}
