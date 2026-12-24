"use client";
// What a proposal changes, what proves each sentence, whom it affects, and what the chat would answer. All of it before the decision.
import { type ReactNode, useState } from "react";
import { and, capital, many, or, sort, when } from "@/lib/words";
import { passes, Question } from "@/parts/checked";
import { Fold, Origin } from "@/parts/parts";
import { To } from "@/parts/to";
import { type Answer, type Check, type Line, mark, type Piece, type Review, type Test } from "./shared";

const PROOF = { sentence: ["With a source for it", "tag good"], piece: ["With the source of the whole piece", "tag"], none: ["Without a source", "tag bad"] };
const SAYS = { new: "New", removed: "It is removed", changed: "Changed" };

/** `before`: the sentences that this person had seen, if it has changed since it was opened */
export const Changes = ({ data, before }: { data: Review; before: Set<string> | null }) => <section className="panel"><h2>What changes</h2>
  {data.steps.map((s, n) => <div key={`step ${n}`} className="notice"><p>{s.says} By {s.by}.{!!s.unsure && ` Nobody has said which half ${many(s.unsure, "test")} belong${s.unsure === 1 ? "s" : ""} to: they stay with the first.`}</p>
    {!!s.lost.length && <Fold title={`${many(s.lost.length, "sentence")} not said any more`}><ul>{s.lost.map((x, i) => <li key={i}>“{x.text}”, in {x.where}</li>)}</ul></Fold>}</div>)}
  {data.broken.map((t, n) => <div key={`broken ${n}`} className="notice bad"><p><b>“{t.a.name}” and “{t.b.name}” would no longer give the same figures. </b>{t.says} {t.by} linked them to be warned of this.</p><To className="button" href={`/content/article/${encodeURIComponent(t.b.id)}`}>See the other one</To></div>)}
  {data.pieces.map(p => <Changed key={`${p.kind} ${p.id}`} p={p} old={data.draft.state === "published"} before={before} />)}</section>;

const Changed = ({ p, old, before }: { p: Piece; old: boolean; before: Set<string> | null }) => <div className="stack">
  <div className="row"><h3>{p.name}</h3><span className="tag">{SAYS[p.state]}</span><span className="note">{sort(p.kind)}, {p.department}</span>{p.kind === "document" ? <To href="/words/texts">See them in Words and texts</To> : <To href={`/content/${p.kind}/${encodeURIComponent(p.id)}`}>See it in Content</To>}</div>
  {p.asked.map(x => <p key={x} className="note">{x}.</p>)}
  {p.changes.map(c => <div key={c.field} className="stack tight"><h4 className="part">{c.name}</h4><div className={p.state === "changed" ? "versus" : ""}>
    {p.state !== "new" && <Sentences name={old ? "Before" : "Published now"} lines={c.before} tag="del" word="Removed" shown={() => !before} />}
    {p.state !== "removed" && <Sentences name={old ? "After" : "Proposed"} lines={c.after} tag="ins" numbers={p.proof.some(x => x.field === c.field)} word={before ? "New since you opened it" : "Added"} shown={l => !before?.has(mark(p, c.field, l))} />}</div></div>)}</div>;

/** The sentences of a side. Those with a number are the ones that need a proof. `shown`: whether what changes in a sentence is marked */
function Sentences({ name, lines, tag: Tag, word, numbers, shown }: { name: string; lines: Line[]; tag: "ins" | "del"; word: string; numbers?: boolean; shown: (l: Line) => boolean }) {
  const List = numbers ? "ol" : "div", Item = numbers ? "li" : "p";
  return <div><h4>{name}</h4>{lines.length ? <List className="sentences">{lines.map((l, n) => { const on = l.changed && shown(l);
    return <Item key={n} className="said-text">{l.parts.map((t, i) => i % 2 && on ? <Tag key={i}>{t}</Tag> : t)}{on && <> <span className={`tag ${Tag === "ins" ? "good" : "bad"}`}>{word}</span></>}</Item>; })}</List> : <p className="note">Nothing</p>}</div>;
}

/** The same for each piece, with its name if there are several */
const Each = ({ title, pieces, children }: { title: string; pieces: Piece[]; children: (p: Piece) => ReactNode }) => <section className="panel"><h2>{title}</h2>{pieces.map(p => <div key={`${p.kind} ${p.id}`} className="stack">{pieces.length > 1 && <h3>{p.name}</h3>}{children(p)}</div>)}</section>;

export const Proofs = ({ pieces }: { pieces: Piece[] }) => <Each title="What proves each sentence" pieces={pieces}>{p => p.kind === "document" ? <p>Words and fixed texts state nothing that needs a proof.</p> : p.state === "removed" ? <p>It is removed: there is nothing to prove.</p>
  : !p.proof.length ? <p>Its texts state nothing that needs a proof: names, descriptions and questions of customers.</p>
  : p.proof.map(part => <div key={part.field} className="stack tight"><h4 className="part">{part.name}</h4><ul className="rows">{part.sentences.map(s => <li key={s.n} className="stack tight"><div className="row"><b>Sentence {s.n}</b><span className={PROOF[s.proof][1]}>{PROOF[s.proof][0]}</span>{!s.new && <span className="note">Does not change</span>}</div>
    <p className="said-text">{s.text}</p>{!!s.sources.length && <div className="from"><Origin sources={s.sources} /></div>}</li>)}</ul></div>)}</Each>;

const STAYS: Record<string, string> = { changes: "Takes the change", gone: "It stops being offered", none: "Not offered" };
export const Whom = ({ pieces }: { pieces: Piece[] }) => <Each title="Whom it affects" pieces={pieces}>{p => p.kind === "document" ? <p>The words and the fixed texts are the same in every country: they change for whoever reads that language.</p>
  : <dl className="facts">{p.countries.flatMap(c => [<dt key={c.id}>{c.name}</dt>, <dd key={`${c.id} says`}>{STAYS[c.state] ?? (c.own ? <>Has its own {c.own.figures.length ? `amount: ${and(c.own.figures)}` : `text: “${c.own.text}”`}.{!!c.own.who.length && ` ${or(c.own.who)} decides.`}</> : "Does not change")}
    {c.own && <> <To href={`/markets/${p.kind}/${encodeURIComponent(p.id)}`} more={{ market: c.id }}>What {c.name} says</To></>}</dd>])}</dl>}</Each>;

const place = (a: Answer) => `${a.country}, ${a.language}`;
export function Simulated({ t, draft }: { t: Test; draft: number }) {
  const s = t.state === "none" ? null : t.said, places = [...new Set(s?.answers.map(place))], worst = s?.answers.find(a => a.verdict === "worse") ?? s?.answers[0], [picked, setPicked] = useState(""), now = places.includes(picked) ? picked : worst && place(worst);
  return <section className="panel"><h2>What the chat would answer</h2>
    {!s ? <p>{t.says}</p> : <><p>Simulation. Of {many(s.n, "test question")}, {s.better + s.worse} {s.better + s.worse === 1 ? "changes" : "change"} and {s.worse} {s.worse === 1 ? "gets" : "get"} worse.</p>
      {!!s.phrases.length && <Fold open title={`${many(s.phrases.length, "phrase")} that no longer ${s.phrases.length === 1 ? "opens" : "open"} the right topic`}><ul>{s.phrases.map((p, n) => <li key={n}>“{p.text}”, {p.country}, {p.language}: right {p.before.right} of {p.before.n} times today, {p.after.right} of {p.after.n} with the change</li>)}</ul></Fold>}
      {!!t.losses && <div className="notice"><p>{t.accepted_loss ? `${t.accepted_by} accepts what gets worse: “${t.accepted_loss}”` : "Nobody has explained why what gets worse is accepted."}</p></div>}
      {places.length ? <><label className="field narrow">Country and language<select value={now} onChange={e => setPicked(e.target.value)}>{places.map(x => <option key={x}>{x}</option>)}</select></label><div className="stack">{s.answers.filter(a => place(a) === now).map((a, n) => <One key={n} a={a} />)}</div></>
        : <p className="note">The change does not touch any answer, so only which topic opens was tested.</p>}
      <p className="note">Asked to {t.model}, {when(t.at)}, against {t.against}.</p><p><To href={`/drafts/${draft}`}>See the whole test</To></p></>}
    <p className="note">Not checked with real data: this company has no system for it.</p></section>;
}
const One = ({ a }: { a: Answer }) => <div className="boxed stack tight"><p>“{a.asked}”</p><div className="versus">{([["Today", a.before], ["With the change", a.after]] as const).map(([name, x]) => <div key={name}><h4>{name}</h4><p className="said-text">{!x ? "Not asked." : x.error ? "The model failed." : x.text || "It says nothing."}</p></div>)}</div>
  {a.verdict ? <div className="row"><span className={`tag ${({ better: "good", worse: "bad" } as Record<string, string>)[a.verdict] ?? ""}`}>{capital(a.verdict)}</span><span className="note">Said by a person who read both.{a.note && ` “${a.note}”`}</span></div> : <p className="note">Nobody has said whether it is better.</p>}</div>;

/** What whoever signs has to know of the full check */
export function Checked({ c }: { c?: Check }) {
  if (!c) return <section className="panel"><h2>The full check</h2><p>It was not done: this change does not need it.</p></section>;
  const f = c.figures, verb = (n: number, one: string, several: string) => `${n} ${n === 1 ? one : several}`;
  return <section className="panel"><h2>The full check</h2><p>Of {many(f.questions, "question")}, {verb(f.better, "improves", "improve")}, {verb(f.same, "comes out the same", "come out the same")}, {verb(f.unclear, "is not clear", "are not clear")} and {verb(f.worse, "gets worse", "get worse")}.</p>
    {!!c.rows.length && <ul className="rows">{c.rows.map((r, n) => <li key={n} className="stack tight"><Question r={r} /><p>{passes(r.before)} today, {passes(r.after)} with the change.</p>{r.reason ? <p className="quote">{r.reason.by} accepts it: “{r.reason.text}”</p> : <p className="note">Nobody has said why it is accepted.</p>}</li>)}</ul>}
    <p className="note">Asked to {c.model}, {when(c.at)}, {c.repeat} {c.repeat === 1 ? "time" : "times"} each version, against release {c.against}.</p>
    {c.experiments.every(Boolean) && <p><To href={`/experiments/${c.experiments[1]}`} more={{ against: c.experiments[0]! }}>Read all the replies</To></p>}</section>;
}
