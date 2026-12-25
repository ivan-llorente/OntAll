"use client";
// "Does it improve?", in a draft: the same questions with the draft and with what customers get now, side by side.
// Nothing here calls the model until somebody presses a button that says how much it costs.
import { Fragment, type ReactNode, useEffect, useRef, useState } from "react";
import { askFor, type Desk, type Refused } from "@/lib/desk";
import { and, many } from "@/lib/words";
import { Choices, type Engine, NoModel, price, Table, useHold, Wrong } from "./parts";
import { To } from "./to";

const WAIT = 1500;
const when = (at: string) => new Date(at).toLocaleString("en-GB", { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" });
const WHY = { concepts: "shares concepts with it", words: "uses similar words", mistake: "has opened by mistake", added: "added by you" };
const VERDICTS: [string, string][] = [["better", "Better"], ["same", "Same"], ["worse", "Worse"]];

type Named = { id: string; name: string };
type Near = Named & { why: keyof typeof WHY };
type Side = { right: number; n: number; opened: Named[] };
type Phrase = { text: string; language: string; market?: string; expected?: Named; before?: Side; after?: Side; reads?: string };
type Phrases = { phrases: Phrase[]; before: Side; after: Side; better: number; worse: number; unclear: number };
type Reply = { text?: string; error?: string };
type Answer = { article: string; market: string; name: string; country: string; asked: string; language: string; before?: Reply; after?: Reply; facts: string[]; mark: boolean; verdict?: string; by?: string; note?: string };
type Result = {
  id: number; found: Phrases; others: Phrases; near: Near[]; targets: Named[]; answers: Answer[]; losses: number; accepted_loss?: string; accepted_by?: string; wanted: number; model: string; at: string; base_label: string; release_label: string; stops: boolean; published_at?: string; cost?: number; missing: number; repeat: boolean; outdated: boolean };
type Plan = { n: number; repeat: number; again: number; cost?: number; few: (Named & { n: number })[]; targets: Named[]; phrases: number; others: number; answers: number; near: Near[]; extra: string[]; more: Named[] };
type Run = { planned: number; repeats: number; done: number; stopping: boolean };
type Tested = { can: boolean; changed: boolean; stopped: boolean; busy: boolean; engine: Engine; run?: Run; problems: string[]; plan?: Plan; versions: { name: string; result: Result }[]; earlier?: Result; two?: { name: string; card: string; written: boolean; can: boolean; a?: string; b?: string }; try: Named[] };

/** What this person wants in the test: other topics, and to count what is stopped now */
type Asks = { extra: string[] | null; heeds: boolean };

/** What the draft does for the panel. `changed` is another each time that the draft is. ready() saves what is being typed and says whether it could; act() changes the draft, and goes to a part of the page; painted() knows that the result may be another */
type Page = { changed: unknown; ready: () => Promise<boolean>; revision: () => number; act: (name: string, args: object, focus?: string) => Promise<unknown>; painted: () => void };

export function Improve({ desk, id, title = "Does it improve?", changed, ready, revision, act, painted }: Page & { desk: Desk; id: number; title?: string }) {
  const [data, setData] = useState<Tested | null>(null), [error, setError] = useState(""), [busy, setBusy] = useState(false), [typed, setTyped] = useState<Record<string, string>>({}), [open, setOpen] = useState<string[]>([]), [{ extra, heeds }, setAsks] = useState<Asks>({ extra: null, heeds: false });
  const box = useRef<HTMLElement>(null), hold = useHold(box), asks = useRef<Asks>({ extra, heeds }), on = useRef({ turn: 0, was: false, seen: "", timer: undefined as ReturnType<typeof setTimeout> | undefined }).current;
  const given = () => ({ id, ...(asks.current.extra ? { extra_topics: asks.current.extra } : {}), ...(asks.current.heeds ? { stops: true } : {}) });
  const again = (ms: number) => { clearTimeout(on.timer); on.timer = setTimeout(load, ms); };

  function take(got: Tested) {
    clearTimeout(on.timer); if (got.run) again(WAIT);
    if (on.was && !got.run) { desk.say("The test has finished."); setTyped({}); }
    on.was = !!got.run;
    const next = JSON.stringify(got); if (next === on.seen) return;
    on.seen = next; const back = hold(); setData(got); back(); painted();
  }
  async function load() {
    clearTimeout(on.timer); const now = ++on.turn;
    try { const got = await desk.call<Tested>("draft_test_get", given()); if (now === on.turn && desk.alive()) take(got); }
    catch (e) { if (now === on.turn && desk.alive()) { setError((e as Error).message); if (on.was) again(WAIT * 3); } }
  }
  useEffect(() => { again(data ? 700 : 0); return () => clearTimeout(on.timer); }, [changed]);
  /** Something that a person presses. What comes back is what the panel shows */
  async function send(name: string, args: object, done = "") {
    const back = hold(); setBusy(true); setError("");
    try { const got = await desk.call(name, args); if (!desk.alive()) return; if (got.versions) take(got); else await load(); if (done) desk.say(done); } catch (e) { setError((e as Error).message); if ((e as Refused).status === 409) load(); } finally { setBusy(false); back(); }
  }
  async function change(args: object, focus?: string) { setBusy(true); setError(""); await act("alternative", args, focus); await load(); setBusy(false); }
  async function begin() {
    const back = hold(); setBusy(true); setError(""); const saved = await ready(); setBusy(false);
    if (!saved) { back(); return setError("First settle what is above: the last change is not saved."); }
    await send("draft_test", { ...given(), revision: revision() }, "Testing…"); back();
  }
  const other = (next: Partial<Asks>) => { asks.current = { ...asks.current, ...next }; setAsks(asks.current); return load(); };
  /** A part that stays open when what is around it goes and comes back */
  const part = (key: string, title: string, ...inside: ReactNode[]) => <details className="fold" open={open.includes(key)} onToggle={e => { const is = e.currentTarget.open; setOpen(all => is === all.includes(key) ? all : is ? [...all, key] : all.filter(x => x !== key)); }}><summary>{title}</summary>{inside.map((x, n) => <Fragment key={n}>{x}</Fragment>)}</details>;
  const field = (key: string, label: string, value: string, rows?: number) => { const given = { id: `improve-${key}`, maxLength: 2000, value: typed[key] ?? value, onChange: (e: { target: { value: string } }) => setTyped({ ...typed, [key]: e.target.value }) }; return <label className="field">{label}{rows ? <textarea rows={rows} {...given} /> : <input {...given} />}</label>; };

  // ---- What came out
  const count = (x?: Side) => x ? `${x.right} of ${x.n}` : "Not asked";
  const phrases = (all: Phrase[]) => { const cell = (x?: Side) => x ? <div><b>{count(x)} right</b><div>{x.opened.length ? and(x.opened.map(t => t.name)) : "Opens none"}</div></div> : <div><span className="note">Not asked, or no result</span></div>;
    return <Table cls="improved" heads={["Phrase", "Published", "With the draft"]} rows={all.map((p, n) => ({ key: n, cells: [<><div>{p.text}</div><div className="note small">{[p.language, p.market, p.expected && `should open ${p.expected.name}`].filter(Boolean).join(" · ")}</div></>, cell(p.before), cell(p.after)] }))} />; };
  const group = (title: string, all: Phrase[]) => !!all.length && <><h4>{title} ({all.length})</h4>{phrases(all)}</>, by = (x: Phrases, reads: string) => x.phrases.filter(p => p.reads === reads), still = (x: Phrases) => x.phrases.filter(p => p.reads === "same" || !p.reads);
  const Row = ({ title, tags, children }: { title: string; tags?: ReactNode; children: ReactNode }) => <div className="answer stack"><div className="row"><h3>{title}</h3>{tags}</div>{children}</div>;
  const tags = (x: Phrases) => <>{!!x.better && <span className="tag good">{x.better} better</span>}{!!x.worse && <span className="tag bad">{x.worse} worse</span>}{!!x.unclear && <span className="tag wait">{x.unclear} not clear</span>}</>;

  const found = (r: Result, key: string) => { const f = r.found; return Row({ title: "Found", tags: tags(f), children: !f.phrases.length ? <p>{r.targets.length ? "There are no phrases to ask in the countries where it changes." : "Same as before: the description has not changed."}</p>
    : <><p className="counted">Before {count(f.before)} phrases, now {count(f.after)}.</p>{part(`${key}-found`, "Which ones", group("Now they open well", by(f, "better")), group("They no longer open well", by(f, "worse")), group("Not clear", by(f, "unclear")), group("The same as before", still(f)))}</> }); };
  const neighbours = (r: Result, key: string) => { const o = r.others, n = o.phrases.length; return !!r.near.length && Row({ title: "Neighbouring pieces", tags: tags(o), children: <><p className="counted">{!n ? "Their topics have no phrases, so nobody knows whether they lose." : `${many(n, "phrase")}, ${o.worse ? `${o.worse} ${o.worse === 1 ? "gets" : "get"} worse` : "none gets worse"}.`}</p>{group("They get worse", by(o, "worse"))}
    {part(`${key}-near`, `Which ones: ${many(r.near.length, "topic")}`, <ul>{r.near.map(t => <li key={t.id}>{t.name}: {WHY[t.why]}</li>)}</ul>, group("Not clear", by(o, "unclear")), group("Better", by(o, "better")), group("The same as before", still(o)))}</> }); };
  const said = (x?: Reply) => !x ? <p className="note">Not asked yet.</p> : x.error ? <p className="note">No result: {x.error}</p> : <p className="said-text">{x.text || "It says nothing."}</p>;
  function answers(r: Result, live: boolean) {
    const waiting = r.answers.filter(a => !a.verdict).length;
    return !!r.answers.length && Row({ title: "Answered well", tags: !!waiting && <span className="note">{waiting} without your opinion</span>, children: <><p className="note">Code points out facts. Whether the new answer is better is for you to say.</p>{r.answers.map(a => {
      const at = `${r.id}/${a.article}/${a.market}`, can = live && a.mark && a.before && a.after && !a.before.error && !a.after.error, give = (verdict: string, done: string) => send("draft_verdict", { test: r.id, article: a.article, market: a.market, verdict, note: typed[at] ?? a.note ?? "" }, done);
      return <div key={at} className="boxed stack"><div><h4>{a.name} · {a.country}</h4><p>“{a.asked}”<span className="note"> {a.language}</span></p></div><div className="versus"><div><h4>Published</h4>{said(a.before)}</div><div><h4>With the draft</h4>{said(a.after)}</div></div>
        {a.facts.length ? <ul className="facts-seen">{a.facts.map(f => <li key={f}>{f}</li>)}</ul> : a.before?.text && a.after?.text && <p className="note">Code sees no figure lost, no other language and nobody else taking the case.</p>}
        {can ? <><Choices label={`The new answer in ${a.country}`} all={VERDICTS} now={a.verdict ?? ""} pick={v => !busy && give(v, `${VERDICTS.find(x => x[0] === v)![1]}. Saved.`)} /><div className="row gap">{field(at, "Note, if you want", a.note ?? "")}{a.verdict && <button type="button" disabled={busy} onClick={() => give(a.verdict!, "Saved.")}>Save the note</button>}</div></>
          : a.verdict && <p>{VERDICTS.find(v => v[0] === a.verdict)![1]}, says {a.by}.{a.note && ` “${a.note}”`}</p>}</div>;
    })}</> });
  }
  const loss = (r: Result, live: boolean) => !!r.losses && <div className="boxed stack lost"><h3>{many(r.losses, "thing")} {r.losses === 1 ? "gets" : "get"} worse</h3><p>Try another wording, or explain why you accept the loss. Whoever signs will see it.</p>{r.accepted_loss && <p>“{r.accepted_loss}” {r.accepted_by}.</p>}
    {live && data!.can && <>{field(`loss-${r.id}`, "Why you accept it", r.accepted_loss ?? "", 2)}<div className="row"><button type="button" disabled={busy} onClick={() => send("draft_accept_loss", { test: r.id, text: typed[`loss-${r.id}`] ?? r.accepted_loss ?? "" }, "Saved. Whoever signs will see it.")}>{r.accepted_loss ? "Change the explanation" : "Save the explanation"}</button></div></>}</div>;
  function result(r: Result, name: string, live = true) {
    const key = name || "one", asked = [...r.found.phrases, ...r.others.phrases], repeated = asked.some(p => (p.before?.n ?? 0) > 1 || (p.after?.n ?? 0) > 1);
    return <div key={`result ${key} ${live}`} className={`stack${live ? "" : " old"}`}>{name && <h3>Version {name}</h3>}{found(r, key)}{answers(r, live)}{neighbours(r, key)}{loss(r, live)}
      <p className="note small">{[repeated && `What changed was asked up to ${r.wanted} times on each side. Repetitions guide, they do not prove.`, `${many(asked.length, "phrase")} and ${many(r.answers.length, "answer")}, with ${r.model}, ${when(r.at)}.`, `${r.base_label}, against ${r.release_label}.`, r.stops ? "It counted what is stopped now." : "It ignored what is stopped now.",
        r.published_at && `Published: tested ${when(r.published_at)}.`, r.cost && `The test cost ${price(r.cost)}.`].filter(Boolean).join(" ")}</p></div>;
  }

  /** Two wordings of a topic, one beside the other */
  function wordings(d: Tested, t: NonNullable<Tested["two"]>) {
    const results = Object.fromEntries(d.versions.map(v => [v.name, v.result])), before = d.versions.find(v => v.result)?.result.found.before;
    if (!t.written) results.A = results.B;      // the same text
    const one = (name: "A" | "B", text?: string) => { const r = results[name]; return <div className="boxed stack"><h4>{name === "A" ? "Version A, kept" : "Version B, the one you are writing"}</h4><p>{text ?? "It is removed."}</p>
      <p className="note">{!r ? "Not tested yet." : `Found: ${count(r.found.after)}. Neighbours that get worse: ${r.others.worse}. ${r.answers.length ? `Answers worse: ${r.answers.filter(a => a.verdict === "worse").length}.` : ""}`}</p>{t.can && <div className="row"><button type="button" disabled={busy} aria-label={`Use version ${name}`} onClick={() => change({ do: "use", keep: name })}>Use this one</button></div>}</div>; };
    return <div className="stack"><h3>Two wordings of “{t.name}”</h3>{!t.written && <p>Version B is still the same as A. Change the name or the description of the topic above, and test both.</p>}{before && <p>Published: {count(before)} phrases open well.</p>}<div className="versus">{one("A", t.a)}{one("B", t.b)}</div>{!t.written && <To href={`/drafts/${id}`} more={{ kind: "topic", card: t.card }}>Write version B</To>}</div>;
  }

  /** What the test will ask, before paying for it */
  function what(d: Tested, p: Plan) {
    return part("what", "What it asks", <ul>{!!p.targets.length && <><li>{many(p.phrases, "phrase")} of {and(p.targets.map(t => t.name))}</li><li>{many(p.others, "phrase")} of the neighbouring topics, to see that they lose nothing</li></>}{!!p.answers && <li>{many(p.answers, "question")} in a whole conversation, one for each article and country where the text changes</li>}</ul>,
      <p className="note">Each one is asked with the draft and with what is published, unless the answer is already known.</p>,
      !!p.targets.length && <><h4>Neighbouring topics</h4>{p.near.length ? <ul>{p.near.map(t => <li key={t.id}>{t.name}: {WHY[t.why]} {t.why === "added" && p.extra.includes(t.id) && <button type="button" className="plain" aria-label={`Take out ${t.name}`} onClick={() => other({ extra: p.extra.filter(x => x !== t.id) }).then(() => document.getElementById("improve-more")?.focus())}>Take out</button>}</li>)}</ul> : <p className="note">None looks like it.</p>}
        {d.can && <label className="field narrow">Add another topic<select id="improve-more" value="" onChange={e => e.target.value && other({ extra: [...p.extra, e.target.value] }).then(() => desk.say("Added."))}><option value="">Choose a topic…</option>{p.more.map(t => <option key={t.id} value={t.id}>{t.name}</option>)}</select></label>}</>);
  }
  /** What to do now */
  function action(d: Tested, p: Plan) {
    const r = d.versions.at(-1)?.result, nothing = !p.n && !p.repeat && !p.again, half = r && r.missing && !r.outdated;
    if (nothing && !d.versions.length) return <p>There is nothing to test: what you have changed does not move which topic opens or what an article says.</p>;
    const name = !p.n && !p.repeat ? "Use the results without the stops" : !p.n ? `Finish repeating ${many(p.repeat, "phrase")}` : half && p.n === d.versions.reduce((n, v) => n + v.result.missing, 0) ? `Repeat the ${p.n} without a result` : r ? "Test again" : "Test the draft";
    return <>{p.few.map(t => <div key={t.id} className="notice"><p>{t.n ? `${t.name}: only ${many(t.n, "phrase")}. This says little.` : `${t.name} has no phrases, so nobody can know whether it is found.`}</p><To className="button" href={`/finding/${encodeURIComponent(t.id)}`} more={{ draft: id }}>Write more phrases</To></div>)}
      {d.can && (d.stopped || heeds) && <div><label className="check"><input type="checkbox" id="improve-stops" checked={heeds} onChange={e => other({ heeds: e.target.checked })} />Count what is stopped now, as the chat does</label><p className="note">Without it, the test answers as if nothing were stopped. A test that counts the stops cannot be sent to sign.</p></div>}
      {!nothing && (!d.can ? <p className="note">You can read the result. To run a test you need permission to propose changes. {askFor(desk.me)}</p> : <><div className="row"><button type="button" id="improve-go" className="main" disabled={busy || !d.engine.ready || d.busy} onClick={begin}>{name}{!!p.n && ` · ${many(p.n, "conversation")} · ${p.cost == null ? "price not known yet" : `${price(p.cost)}, more if something changes`}`}</button></div>
        {d.engine.ready ? <p className="note">{d.busy ? "Another test is running now: wait until it finishes." : `It calls ${d.engine.model} with your key and costs money.${p.cost == null ? "" : " The price is an estimate from the last test."}`}</p> : <NoModel engine={d.engine} />}</>)}
      {(!nothing || !!p.targets.length && d.can) && what(d, p)}</>;
  }
  const running = (run: Run) => { const all = run.planned + run.repeats; return <><p className="note">Neither the test nor the draft reaches customers. You can go on writing: the test uses the text as it was when it began.</p>
    <div className="boxed stack"><div className="row"><p>Asked {run.done} of {all}.{!!run.repeats && ` ${many(run.repeats, "conversation")} to repeat what changed.`}</p><div className="push"><button type="button" id="improve-stop" disabled={busy || run.stopping} onClick={() => send("draft_test_stop", { id })}>{busy || run.stopping ? "Stopping…" : "Stop"}</button></div></div><progress max={all || 1} value={run.done} aria-label="Conversations done" /></div></>; };

  function shown(d: Tested) {
    if (d.run) return running(d.run);
    if (!d.changed && !d.two) return <p>Change something and test it here against what is published. Neither the test nor the draft reaches customers.</p>;
    const live = d.versions.at(-1), r = live?.result, tested = live && (!d.two?.written || live.name === "B"), tried = d.versions.length;
    return <>{d.earlier && <p className="notice">You have changed the text. The previous result no longer counts.</p>}
      {d.problems.length ? <div className="notice bad"><div className="stack"><p>It cannot be tested until this is put right:</p><ul>{d.problems.slice(0, 8).map(x => <li key={x}>{x}</li>)}{d.problems.length > 8 && <li>And {d.problems.length - 8} more</li>}</ul></div></div>
        : r?.outdated ? <p className="notice">Compared with an earlier version. Test again.</p>
        : tested && r && (r.missing || r.repeat) ? <p className="notice">{r.missing ? `${many(r.missing, "conversation")} without a result: the model failed, or the test was stopped. What was done is kept.` : "The test was stopped before it repeated what changes. What was done is kept."}</p>
        : !d.earlier && !tested && d.plan && !!(d.plan.n || d.plan.repeat) && <p>{tried ? "You have not tested version B yet." : "You have changed the piece and have not tested it yet."}</p>}
      {d.plan && action(d, d.plan)}{d.two && wordings(d, d.two)}
      {d.versions.map(v => v.name === "A" && tried > 1 ? <Fragment key="A">{part("version-a", "Everything about version A", result(v.result, "A"))}</Fragment> : result(v.result, d.two && !d.two.written ? "A" : v.name))}
      {d.earlier && result(d.earlier, "", false)}
      {!!d.try.length && !!(tried || d.earlier) && <div className="stack"><div className="row">{d.try.map(t => <button key={t.id} type="button" disabled={busy} onClick={() => change({ do: "try", card: t.id }, "topic-covers")}>Try another wording of “{t.name}”</button>)}</div><p className="note">It keeps this wording as version A and you write B. Both are tested, and you choose one.</p></div>}</>;
  }
  return <section className="panel improve" id="improve" tabIndex={-1} ref={box}><h2>{title}</h2><div className="stack wide">{data && shown(data)}</div><Wrong>{error}</Wrong></section>;
}
