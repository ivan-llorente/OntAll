"use client";
// Where a failure broke: /experiments/<n>/<question>. The page shows what happened and what can be checked, and asks one thing at a time.
// First, the part of the system where code sees that it broke, with what shows it and what is changed to correct it (diagnosis.py). A person has the last word:
// the causes come from the server only once somebody has said that the reply is not correct.
import { Fragment, useEffect, useRef, useState } from "react";
import { Screen, useRest } from "@/frame/screen";
import { type Desk, Refused } from "@/lib/desk";
import type { Attempt } from "@/lib/experiment";
import type { Named } from "@/lib/happened";
import { capital, when, words } from "@/lib/words";
import { Crumbs, Facts, Fold, Table, useAct, useAfter } from "@/parts/parts";
import { To } from "@/parts/to";
import { Broke } from "./broke";
import { Cause, Correct } from "./causes";
import { Checks, End } from "./checks";
import { type Failure, Reply, Section, type Send, Tried } from "./shared";

const WAIT = 1500;
const STATE = { new: ["Nobody has looked at it", "tag"], watching: ["It did not happen again", "tag wait"], looking: ["Being looked at", "tag wait"], assigned: ["Somebody has it", "tag wait"], solved: ["Solved", "tag good"], accepted: ["Closed by hand", "tag"] };

export default function Page() {
  const [experiment, item] = useRest(), key = { experiment: Number(experiment), item };
  return <Screen name="experiments" exact={false} load={async (desk): Promise<Failure | null> => {
    if (!/^\d{1,9}$/.test(experiment)) throw new Refused("There is no such experiment. Go back to Experiments.", 400);
    return desk.me && desk.call<Failure>("failure_get", key);
  }}>{(desk, data) => <><Crumbs><To href="/experiments">Experiments</To><To href={`/experiments/${experiment}`}>Experiment {experiment}</To></Crumbs>
    {data ? <Broken desk={desk} key_={key} first={data} /> : <><div className="head"><h1>Who are you?</h1></div><p className="notice">Looking for where a failure broke depends on what each person may do. Pick somebody of the staff in the header: the sign-in is simulated.</p></>}</>}</Screen>;
}

const running = (d: Failure) => Object.entries(d.checks).find(([, c]) => c.last?.running)?.[0] as keyof Failure["checks"] | undefined;

function Broken({ desk, key_, first }: { desk: Desk; key_: { experiment: number; item: string }; first: Failure }) {
  const [d, setData] = useState(first), [turn, setTurn] = useState(0), sending = useRef(false), was = useRef(running(first)), box = useRef<HTMLDivElement>(null), after = useAfter(), get = () => desk.call<Failure>("failure_get", key_), kind = running(d);
  const act = useAct(async () => { const got = await get(); if (!desk.alive()) return; act.clear(); setData(got); setTurn(n => n + 1); });
  const send: Send = async (name, body, done, at) => {
    if (sending.current) return;
    sending.current = true;
    const ok = await act.run(async () => {
      const got = await desk.call(name, { ...key_, was: d.updated, ...body }); if (!desk.alive()) return;
      if (name === "failure_draft") return desk.visit(`/drafts/${got.id}`, { kind: got.kind, card: got.card });
      setData(got); setTurn(n => n + 1); desk.say(done); after(() => { if (at) document.getElementById(at)?.focus(); });
    });
    sending.current = false; if (!ok) after(() => box.current?.scrollIntoView({ block: "center" }));
  };
  useEffect(() => {      // while the model is being asked, the page asks how it goes
    const before = was.current; was.current = kind;
    if (!kind) { if (before) desk.say(before === "confirm" && d.state === "solved" ? "It is solved." : `Finished. ${d.checks[before].last?.says || ""}`); return; }
    let on = true, t = setTimeout(look, WAIT);
    async function look() { try { const got = sending.current ? null : await get(); if (on && got && !sending.current) return setData(got); } catch { /* it asks again */ } if (on) t = setTimeout(look, WAIT); }
    return () => { on = false; clearTimeout(t); };
  }, [d]);

  const named: Named = { topic: id => d.names.topics[id] || words(id), language: id => d.names.languages[id] || id, market: id => d.names.markets[id] || id }, [name, cls] = STATE[d.state], given = { desk, d, send, busy: act.busy };
  return <>
    <div className="head"><div><h1>{d.asked}</h1><p className="row"><span className={cls}>{name}</span><span className="note">{[d.market, d.language].filter(Boolean).join(", ")}</span><b>{d.of ? `Passes ${d.pass} of ${d.of}` : "Not repeated"}</b>{!!d.lost && <span className="note">{d.lost} without an answer</span>}</p><p className="note">Failure {d.place} of {d.failed} in experiment {d.experiment}.</p></div>
      {d.next && <To className="button" href={`/experiments/${d.experiment}/${encodeURIComponent(d.next)}`}>Read the next one</To>}</div>
    <div ref={box} hidden={!act.failed}>{act.wrong}</div>
    <div className="columns finding-one"><div className="stack wide"><Standing d={d} item={key_.item} />
        <Section id="broke" title="Where it broke"><Broke {...given} /></Section><Section id="answered" title="What it answered"><Answered d={d} named={named} /></Section>
        <Section id="correct" title="The one that does not pass, is it correct for the customer?"><Correct {...given} /></Section>{d.correct === "no" && <Section id="cause" title="Where do you think it broke?"><Cause key={turn} {...given} /></Section>}
        <Section id="doubt" title="To get out of doubt"><Checks {...given} named={named} stop={() => desk.call("failure_stop", key_)} /></Section><Section id="end" title="When it ends"><End key={turn} {...given} named={named} stop={() => desk.call("failure_stop", key_)} /></Section>
        {!!d.done.length && <section className="panel"><Fold title={`What has been done with it (${d.done.length})`}><Table heads={["What", "Who", "When"]} rows={d.done.map((x, n) => ({ key: n, cells: [<>{capital(x.what)}{(x.detail || x.why) && <span className="note block">{[x.detail && `${x.detail}.`, x.why && `“${x.why}”`].filter(Boolean).join(" ")}</span>}</>, x.by, when(x.at)] }))} /></Fold></section>}</div>
      <aside className="stack wide"><About d={d} /></aside></div></>;
}

/** Who has it, or how it was closed */
function Standing({ d, item }: { d: Failure; item: string }) {
  const { closed: c, cause } = d;
  if (!c && !d.has && !d.reader && !cause?.notice && d.runs.length < 2) return null;
  return <div className="stack">{c ? <div className="notice good"><p>{c.how === "solved" ? `Solved: it passed the first time in experiment ${c.experiment ?? "that is no longer there"}, and every time when it was repeated on purpose. ${when(c.at)}.` : `Closed by hand, ${when(c.at)}: “${c.why}”`}</p></div>
      : d.has && <p><b>{d.has.mine ? "You have it." : `${d.has.name} has it.`}</b>{cause && ` Cause: ${cause.name.toLowerCase()}.${cause.why ? ` “${cause.why}”` : ""}`}</p>}
    {d.reader && !c && <p className="notice">{d.reads ? "You have been asked to read the reply that does not pass, and to say whether it is correct." : `${d.reader} has been asked to read the reply. The failure stays open.`}</p>}{cause?.notice && <p className="notice">{cause.notice}</p>}
    {d.runs.length > 1 && <p className="note">It has failed in the experiments {d.runs.map((n, i) => <Fragment key={n}>{!!i && ", "}<To href={`/experiments/${n}/${encodeURIComponent(item)}`}>{n}</To></Fragment>)}. It is one failure.</p>}</div>;
}

/** The reply that does not pass, beside one that does if there is any */
function Answered({ d, named }: { d: Failure; named: Named }) {
  const [first] = d.replies, other = d.replies.find(r => r.attempt === d.passing), rest = d.replies.filter(r => r !== first && r !== other), one = (name: string, r: Attempt) => <div><h3>{name}</h3><Reply r={r} named={named} /></div>;
  return <>{other ? <div className="versus">{one("It does not pass", first)}{one("It passes", other)}</div> : <div className="stack">{one("It does not pass", first)}<p className="note">{d.of ? "No other time did it pass, so there is no good one to compare." : "It was not repeated, so there is no good one to compare."}</p></div>}
    {!!rest.length && <Fold title={rest.length > 1 ? `The other ${rest.length} replies` : "The other reply"}><Tried all={rest} named={named} /></Fold>}</>;
}

/** What can be checked, at the side */
function About({ d }: { d: Failure }) {
  const f = d.facts, card = f.card, note = (text: string) => <p className="note">{text}</p>, yes = (ok: boolean, a: string, b: string) => <span className={`tag ${ok ? "good" : "bad"}`}>{ok ? a : b}</span>;
  return <><section className="stack boxed"><h2>What can be checked</h2><Facts rows={[
      ["Topic opened", <><p>{f.opened.map(t => t.name).join(", ") || "None"}</p>{f.right === null ? note("This test does not say which topic should open.") : <>{yes(f.right, "The expected one", "Not the expected one")}{!f.right && note(`Expected: ${f.expected.name}`)}</>}</>],
      ["Card delivered", f.delivered === null ? note("This test is not about a card that a topic gives.") : <>{yes(f.delivered, "Yes", "No")}{note(f.delivered ? "It was in what the topic gave." : "It was not in what the topics gave.")}</>],
      ["Country", d.market || "Not known"], ["Language", d.language],
      ["The test looks for", <>{f.looks?.length ? f.looks.map(([name, values], n) => <p key={n}><span className="note">{name}: </span>{values.join(", ")}</p>) : note(f.looks ? "Only which topic opens, not what is said." : "It is not known.")}{f.changed && note("The test has changed since this run.")}</>]]} /></section>
    <section className="stack boxed"><h2>The card</h2>{card ? <><h3><To href={`/content/${card.kind}/${encodeURIComponent(card.id)}`} more={{ market: Object.keys(d.names.markets).find(k => d.names.markets[k] === d.market) }}>{card.name}</To></h3><p className="said-text">{card.text || "It has no text of its own."}</p>
        {note(!card.there ? `It does not exist in ${d.market}.` : card.own ? `What ${d.market} has of its own.` : d.market ? "The common text: this country has none of its own." : "")}</> : note(f.lost ? "The card that it needs is not in this content." : "Nobody has written the answer: the assistant has to say that it does not know.")}
      {f.published && note("The content that ran is no longer there. This is what customers get now.")}</section></>;
}
