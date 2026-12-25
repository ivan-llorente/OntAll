"use client";
// The passages that say something and that no piece uses, with what a person can do with each one.
// All the texts are of documents: they are shown as text and nothing else.
import { type ReactNode, useRef, useState } from "react";
import { Screen } from "@/frame/screen";
import type { Desk } from "@/lib/desk";
import { many } from "@/lib/words";
import { useAct, useAfter, Wrong } from "@/parts/parts";
import { To } from "@/parts/to";
import { KIND } from "../kinds";
import { type Cells, Figures, placed, Row, Trail, type Weight, WEIGHTS, type Where } from "../shared";

type Named = { id: string; name: string };
type Passage = { id: number; text: string; cells?: Cells; source: number; source_name: string; place: Where; weight: Weight; topic?: string; settles: boolean; no_kind: boolean; asked?: Named & { by: string } };
type Loose = { total: number; no_kind: number; unseen: number; counts: Record<"loose" | "used" | "not_knowledge" | "history" | "future" | "unread" | "waiting", number>; groups: { name: string; passages: Passage[] }[]; pieces: (Named & { kind: string })[]; topics: Named[]; people: Named[] };

export default () => <Screen name="sources" exact={false} load={desk => desk.call<Loose>("loose_list")}>{(desk, r) => <>
  <div><Trail /><div className="head"><div><h1>Passages without a place</h1><p className="note">They say something, and no piece uses it. Say what to do with each one.</p></div></div></div>
  {!r.total ? <div className="empty"><h2>No document has been read yet</h2><p>First add a source and say how much it weighs.</p><To className="button" href="/sources">See the sources</To></div> : <All desk={desk} r={r} />}</>}</Screen>;

function All({ desk, r }: { desk: Desk; r: Loose }) {
  const c = r.counts, soon = !!(c.unread || c.waiting);
  return <><Figures all={[[c.loose, "without a place"], [c.used, "used in a piece"], [c.not_knowledge, "not knowledge"], [c.history, "history"], [c.future, "for later"], ...(c.unread ? [[c.unread, "not read yet"] as [number, string]] : []), ...(c.waiting ? [[c.waiting, "read, not written yet"] as [number, string]] : [])]} />
    {!!r.no_kind && <p className="notice">No kind of piece fits {many(r.no_kind, "passage")}. If they are many, the assistant may need a new kind.</p>}
    {!!r.unseen && <p className="note">{many(r.unseen, "more passage")} {r.unseen === 1 ? "is" : "are"} of sources with internal content of other departments.</p>}
    {!r.groups.length ? <div className="empty"><h2>{soon ? "Nothing here yet" : "Every passage has a place"}</h2><p>{soon ? "They appear here once the passages have been read and written." : "There is nothing to decide."}</p></div>
      : <><datalist id="pieces">{r.pieces.map(p => <option key={`${p.kind} ${p.id}`} value={called(p)} />)}</datalist>{r.groups.map((g, n) => <section key={n} className="panel"><h2>{g.name} ({g.passages.length})</h2><ol className="passages">{g.passages.map(p => <One key={p.id} desk={desk} r={r} p={p} />)}</ol></section>)}</>}</>;
}
const called = (p: Loose["pieces"][number]) => `${p.name} (${KIND[p.kind].toLowerCase()})`;
const SAID = { not_knowledge: "It is not knowledge.", asked: "Asked.", no_kind: "Noted: no kind of piece fits." };
type Way = "piece" | "existing" | "asked";

function One({ desk, r, p }: { desk: Desk; r: Loose; p: Passage }) {
  const [said, setSaid] = useState(""), [way, setWay] = useState<Way | null>(null), [name, setName] = useState(""), [topic, setTopic] = useState(r.topics.some(t => t.id === p.topic) ? p.topic! : r.topics[0]?.id ?? ""), [which, setWhich] = useState(""), [who, setWho] = useState(r.people[0]?.id ?? ""), [missing, setMissing] = useState("");
  const { busy, run, wrong } = useAct(), after = useAfter(), li = useRef<HTMLLIElement>(null), from = useRef<HTMLButtonElement>(null);
  const send = (decision: string, body: object = {}) => { setMissing(""); return run(async () => {
    const got = await desk.call<{ draft?: { id: number; kind: string; card: string } }>("loose_decide", { passage: p.id, decision, ...body });
    if (got.draft) return desk.visit(`/drafts/${got.draft.id}`, { kind: got.draft.kind, card: got.draft.card });
    const text = SAID[decision as keyof typeof SAID]; setSaid(text); desk.say(text); after(() => li.current?.focus());
  }); };
  if (said) return <li ref={li} tabIndex={-1}><div className="note small">{placed(p.place)}</div><p className="note">{said}</p></li>;

  const opens = (to: Way, text: string) => <button type="button" disabled={busy} onClick={e => { from.current = e.currentTarget; setMissing(""); setWay(to); }}>{text}</button>;
  const form = (go: string, done: () => void, inside: ReactNode) => <form key={way} className="boxed stack" onSubmit={e => { e.preventDefault(); done(); }}>{inside}<div className="row"><button className="main" disabled={busy}>{go}</button><button type="button" onClick={() => { setWay(null); after(() => from.current?.focus()); }}>Cancel</button></div></form>;
  const existing = () => { const x = r.pieces.find(x => called(x) === which); if (!x) return setMissing("Choose one of the list."); send("existing", { kind: x.kind, card: x.id }); };
  const may = !!(r.topics.length || r.pieces.length || p.settles);
  return <li ref={li}><div className="note small"><To href={`/sources/${p.source}`}>{p.source_name}</To><div>{placed(p.place)}</div><div>{WEIGHTS[p.weight][0]}</div></div><div className="stack tight">
    {p.asked && <p><span className="tag wait">{p.asked.id === desk.me!.id ? `${p.asked.by} asks you` : `Asked to ${p.asked.name}`}</span></p>}{p.no_kind && <p><span className="tag other">No kind of piece fits</span></p>}
    {p.cells ? <Row cells={p.cells} /> : <p className="said-text">{p.text}</p>}
    {!may ? <p className="note">Somebody of its department decides.</p> : <><div className="row">
        {!!r.topics.length && opens("piece", "Create a piece")}{!!r.pieces.length && opens("existing", "Add it to an existing one")}{p.settles && <button type="button" disabled={busy} onClick={() => send("not_knowledge")}>It is not knowledge</button>}
        {!!r.people.length && !!(r.topics.length || r.pieces.length) && opens("asked", "Ask somebody")}{p.settles && !p.no_kind && <button type="button" disabled={busy} onClick={() => send("no_kind")}>No kind of piece fits</button>}</div>
      {way === "piece" && form("Create it", () => send("piece", { topic, name }), <><label className="field">What would a customer ask?<input required autoFocus maxLength={200} value={name} onChange={e => setName(e.target.value)} /></label><label className="field">Topic<select value={topic} onChange={e => setTopic(e.target.value)}>{r.topics.map(t => <option key={t.id} value={t.id}>{t.name}</option>)}</select></label></>)}
      {way === "existing" && form("Open that piece", existing, <label className="field">Which one?<input required autoFocus list="pieces" placeholder="Write part of its name" value={which} onChange={e => setWhich(e.target.value)} /></label>)}
      {way === "asked" && form("Ask", () => send("asked", { to: who }), <label className="field">Who?<select autoFocus value={who} onChange={e => setWho(e.target.value)}>{r.people.map(x => <option key={x.id} value={x.id}>{x.name}</option>)}</select><small>They see it at the top of this page.</small></label>)}
      {missing ? <Wrong>{missing}</Wrong> : wrong}</>}</div></li>;
}
