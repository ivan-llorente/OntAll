"use client";
// What came out of the documents about one topic: the pieces that the AI has written beside the passages that prove them, with ?draft= if there is more than one draft.
// All the texts are of documents or of the AI: they are shown as text and nothing else.
import { type ReactNode, useRef, useState } from "react";
import { Screen, useRest } from "@/frame/screen";
import type { Desk } from "@/lib/desk";
import { and, many } from "@/lib/words";
import { type Clash, Disagree } from "@/parts/clash";
import { Invented } from "@/parts/invented";
import { Fold, type Level, Risk, useAct } from "@/parts/parts";
import { Signature } from "@/parts/signature";
import { To } from "@/parts/to";
import { type Cells, day, placed, review, Row, Trail, type Weight, WEIGHTS, type Where } from "../../shared";
import { KIND } from "../../kinds";
import { planOf, Turn, type Turned } from "../../turn";

type Sentence = { text: string; countries?: string[]; mark?: keyof typeof MARK; passages: number[] };
type Piece = { kind: string; id: string; name: string; new: boolean; risk: Level; why?: string; waits?: boolean; by_ai: boolean; opened: boolean; fields: { name: string; country?: string; internal?: boolean; sentences: Sentence[] }[] };
type Said = { id: number; text?: string; hidden?: string; cells?: Cells; source?: number; source_name: string; weight?: Weight; place: Where; language?: string; date?: string; old?: boolean };
type Draft = { id: number; revision: number; state: string; on?: string };
type Review = {
  name: string; draft?: Draft; drafts: Draft[]; at: string; owns: boolean; may_edit: boolean; read: number; loose: number; gaps: number; waiting: number; clashes: Clash[]; next?: { id: string; name: string }; pieces: Piece[]; passages: Said[];
  told: { kind: string; of?: string; sentences: Sentence[] }[]; refused: { why: string; text?: string; piece: string }[]; same: { name: string }[] };

const MARK = { none: ["Without a document", "tag wait"], published: ["Already published, without a document", "tag"], gap: ["Something is missing", "tag bad"], no_rule: ["Without a source that rules", "tag wait"] };

export default function Page() {
  const topic = useRest()[1];
  return <Screen name="sources" exact={false} load={async desk => {
    const draft = Number(new URLSearchParams(location.search).get("draft")), r = await desk.call<Review>("extract_review", { topic, ...(draft ? { draft } : {}) });
    return { r, turned: r.owns ? await planOf(desk, { topic }) : null };
  }}>{(desk, { r, turned }) => <Topic desk={desk} topic={topic} r={r} turned={turned} />}</Screen>;
}

function Topic({ desk, topic, r, turned }: { desk: Desk; topic: string; r: Review; turned: Turned | null }) {
  const d = r.draft, n = r.pieces?.length ?? 0, here = review(topic), reload = () => desk.visit(here, d && r.drafts.length > 1 ? { draft: d.id } : {}), clashing = r.clashes.filter(k => ["open", "asked"].includes(k.state)).length, published = d?.state === "published";
  const count = [n && many(n, "piece"), clashing && `${clashing} clash${clashing === 1 ? "" : "es"}`, r.told?.length && `${many(r.told.length, "rule")} described`, r.gaps && many(r.gaps, "gap")].filter(x => !!x) as string[];
  const loose = !!r.loose && <p><To href="/sources/loose">{many(r.loose, "passage")} of this topic {r.loose === 1 ? "has" : "have"} no place</To></p>, turn = turned && <Turn desk={desk} first={turned} done={reload} />;
  return <>
    <div><Trail /><div className="head"><div><h1>{d ? `${r.name}: ${count.length ? and(count) : "nothing to change"}` : r.name}</h1>
      <p className="note">{!d ? "What the documents say about this topic, turned into pieces that somebody signs." : `Written by the AI from the documents, ${day(r.at)}. ${published ? "It is published." : "Nothing reaches customers yet."}`}
        {d?.on && ` ${published ? "It was for" : "It is for"} ${day(d.on)}: ${published ? "that day it was published" : "it can be signed now, and it is published when that day begins"}.`}</p></div>
      <div className="row"><To className="button" href={`/content/topic/${encodeURIComponent(topic)}`}>See the topic</To>{d && <To className="button" href={`/drafts/${d.id}`}>Open the draft</To>}{r.next && r.next.id !== topic && <To className="button" href={review(r.next.id)}>Next topic: {r.next.name}</To>}</div></div></div>
    {r.drafts.length > 1 && <nav className="tabs" aria-label="The drafts of this topic">{r.drafts.map(x => <To key={x.id} href={here} more={{ draft: x.id }} aria-current={x.id === d?.id ? "page" : undefined}>{x.on ? `For ${day(x.on)}` : `Draft ${x.id}`}</To>)}</nav>}
    {!!r.clashes.length && <section className="stack wide clashes">{r.clashes.map(k => <Disagree key={k.id} desk={desk} k={k} done={reload} />)}</section>}
    {d ? <Written desk={desk} here={here} r={r} d={d} loose={loose} turn={turn} /> : <><div className="empty"><h2>Nothing has been written yet</h2><p>{r.read ? `${many(r.read, "passage")} ${r.read === 1 ? "speaks" : "speak"} of it.` : "No passage about it has been read yet."}</p>{!r.owns && <p className="note">Only the owner of its department can start it.</p>}</div>{loose}{turn}</>}</>;
}

/** The passages at one side and the pieces at the other. A passage has the same number on both, and choosing it lights what it joins */
function Written({ desk, here, r, d, loose, turn }: { desk: Desk; here: string; r: Review; d: Draft; loose: ReactNode; turn: ReactNode }) {
  const [lit, setLit] = useState<number | null>(null), [tries, setTries] = useState(0), [seen, setSeen] = useState(0), [closed, setClosed] = useState(() => new Set(r.pieces.filter(p => p.by_ai && !p.opened))), act = useAct(), box = useRef<HTMLDivElement>(null);
  const n = r.pieces.length, open = ["open", "returned"].includes(d.state), number = new Map(r.passages.map((p, i) => [p.id, i + 1]));
  function light(id: number, side: "says" | "proves") {
    if (lit === id) { setLit(null); return desk.say("Nothing is marked."); }
    setLit(id);
    const proved = box.current!.querySelectorAll(`li[data-proves~="${id}"]`), to = side === "says" ? proved[0] : box.current!.querySelector(`li[data-says="${id}"]`), fold = to?.closest("details"); if (fold) fold.open = true;
    to?.scrollIntoView({ block: "nearest", behavior: matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth" }); desk.say(`Passage ${number.get(id)}: it proves ${many(proved.length, "sentence")}.`);
  }
  const ref = (id: number, side: "says" | "proves") => <button key={id} type="button" className="ref" aria-pressed={lit === id} aria-label={`Passage ${number.get(id)}`} onClick={() => light(id, side)}>{number.get(id)}</button>;
  const sentences = (all: Sentence[]) => <ul className="proved">{all.map((s, i) => <li key={i} data-proves={s.passages.join(" ")} className={lit !== null && s.passages.includes(lit) ? "lit" : undefined}>
    <div><span className="said-text">{s.text}</span>{!!s.countries?.length && <span className="note"> Only in {s.countries.join(", ")}.</span>}{s.mark && <> <span className={MARK[s.mark][1]}>{MARK[s.mark][0]}</span></>}</div><div className="refs">{s.passages.map(id => ref(id, "proves"))}</div></li>)}</ul>;

  /** What nobody has opened is counted, and it is said before sending it */
  async function opened(p: Piece) {
    if (!closed.has(p)) return;
    const without = (on: boolean) => setClosed(was => { const now = new Set(was); if (on) now.delete(p); else now.add(p); return now; });
    without(true); try { await desk.call("piece_open", { draft: d.id, kind: p.kind, card: p.id }); } catch (e) { without(false); desk.say((e as Error).message); }
  }
  const apart = () => act.run(async () => { const got = await desk.call<{ draft: number }>("clash_apart", { id: d.id, revision: d.revision }); desk.say("They are in another draft."); await desk.visit(here, { draft: got.draft }); });
  const first = () => { const p = box.current?.querySelector<HTMLDetailsElement>("details.piece:not([open])"); if (p) { p.open = true; p.querySelector("summary")!.focus(); } };
  return <><div className="against" ref={box}>
      <section className="stack"><h2>What the documents say</h2>{r.passages.length ? <ol className="quoted">{r.passages.map(p => <li key={p.id} data-says={p.id} className={lit === p.id ? "lit" : undefined}>{ref(p.id, "says")}<div className="stack tight">
          {p.cells ? <Row cells={p.cells} /> : <p className={p.text ? "said-text" : "note"}>{p.text ?? p.hidden}</p>}
          <p className="note small">{p.source ? <To href={`/sources/${p.source}`}>{p.source_name}</To> : p.source_name} · {[p.weight && WEIGHTS[p.weight][0], placed(p.place), p.place.section, p.language, p.date && `From ${day(p.date)}`].filter(Boolean).join(" · ")}</p>
          {p.old && <p className="note small">The document has changed since then.</p>}</div></li>)}</ol> : <p className="note">No passage proves anything here.</p>}{loose}</section>
      <section className="stack wide"><h2>What the chat would know</h2><p className="note">{open && !!n && (closed.size ? `You have not opened ${closed.size} of ${n}.` : `You have opened ${n === 1 ? "it" : `all ${n}`}.`)}</p>
        {!!r.waiting && r.waiting < n && open && r.owns && <><div className="row"><button type="button" disabled={act.busy} onClick={apart}>Set apart the {r.waiting === 1 ? "one that waits" : `${r.waiting} that wait`}, to go on with the rest</button></div>{act.wrong}</>}
        {!n && !r.told.length && <p className="note">Nothing changes: no piece came out, or what is published already says it.</p>}
        {r.pieces.map(p => <details key={`${p.kind} ${p.id}`} className="panel piece" onToggle={e => e.currentTarget.open && opened(p)}>
          <summary><h3>{p.name}</h3><span className="note small">{KIND[p.kind] ?? p.kind}</span><span className="tag">{p.new ? "New" : "Changes a piece"}</span>{p.risk === "high" && <Risk level="high" />}{p.waits && <span className="tag bad">Waits for an answer</span>}{!p.by_ai && <span className="tag other">Changed by a person</span>}</summary>
          {p.why && <p className="note small">{p.risk[0].toUpperCase() + p.risk.slice(1)} risk: {p.why}</p>}
          {p.fields.map((f, i) => <div key={i} className="stack tight"><h4 className="part">{[f.name, f.country].filter(Boolean).join(", ")}{f.internal && <> <span className="tag">Only for the staff</span></>}</h4>{sentences(f.sentences)}</div>)}
          {r.may_edit && open && <div className="row"><To className="button" href={`/drafts/${d.id}`} more={{ kind: p.kind, card: p.id }}>Change it</To></div>}</details>)}
        {!!r.told.length && <section className="panel"><h3>Rules and actions</h3><p className="note">The documents describe them. A person writes their conditions: these texts are not in the draft.</p>{r.told.map((t, i) => <div key={i} className="stack tight"><h4 className="part">{[KIND[t.kind], t.of].filter(Boolean).join(": ")}</h4>{sentences(t.sentences)}</div>)}</section>}
        {!!r.same.length && <Fold title={`${many(r.same.length, "piece")} already ${r.same.length === 1 ? "says" : "say"} the same`}><ul>{r.same.map((x, i) => <li key={i}>{x.name}</li>)}</ul></Fold>}
        {!!r.refused.length && <Fold title={`What code took out (${r.refused.length})`}><ul className="rows">{r.refused.map((x, i) => <li key={i}><div>{x.why}</div>{x.text && <p className="note said-text">“{x.text}”</p>}<div className="note small">{x.piece}</div></li>)}</ul></Fold>}</section></div>
    {!!n && <Invented desk={desk} id={d.id} changed={tries} ready={async () => true} revision={() => d.revision} painted={() => setSeen(x => x + 1)} />}
    <div className="columns edit">{!!n && <Signature desk={desk} id={d.id} changed={seen} tries={() => setTries(x => x + 1)} ready={async () => true} revision={() => d.revision} first={first} sends={`Send the ${many(n, "piece")} to be signed`} />}{turn}</div></>;
}
