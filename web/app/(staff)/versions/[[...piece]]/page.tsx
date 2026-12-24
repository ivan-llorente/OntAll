"use client";
// What has changed in a piece and whether it helped: /versions/<kind>/<id>, with ?from= and ?to= for the two that are compared.
// Going back to a version makes a draft. Nothing is published from here.
import { useEffect, useRef, useState } from "react";
import { Screen, useRest } from "@/frame/screen";
import type { Desk } from "@/lib/desk";
import { many, moment, sort } from "@/lib/words";
import { InVersion } from "@/parts/dates";
import { useExporter } from "@/parts/exporter";
import { Area, Facts, Marked, Table, useAct, useAfter } from "@/parts/parts";
import { stops, useStopper } from "@/parts/stopping";
import { To } from "@/parts/to";

type Version = {
  version: number; at: string; who: string; what: string[]; reason?: string; asked: string[]; review: Parameters<typeof InVersion>[0]["all"]; draft?: number; in_use: boolean; removed: boolean; same: boolean; back: boolean;
  found?: { right: number; n: number; model: string; at: string }; helped: { state: keyof typeof HELPED; why?: string; n?: number; before: number; after: number; model: string } };
type List = { name: string; department: string; removed: boolean; control: boolean; versions: Version[]; organised: { says: string; to: { kind: string; id: string } }[] };
type Compared = { changes: { name: string; before: string[]; after: string[] }[]; countries: { name: string; state: keyof typeof COUNTRY }[] };
type Side = { opened: number; again: number; handed: number; days: number };
type Effect = { sides?: [Side, Side]; version: number; whole: boolean };
type Piece = { kind: string; id: string };

const HELPED = { better: ["Better", "tag good"], worse: ["Worse", "tag bad"], same: ["Same", "tag"], unknown: ["Not known yet", "tag"], start: ["Starting point", "tag"] };
const COUNTRY = { changes: ["Changes", "tag wait"], added: ["It begins to exist here", "tag good"], gone: ["It stops existing here", "tag bad"], same: ["The same", "tag"], none: ["Does not exist here", "tag"] };
const FIRST = 20;     // rows until somebody asks for all
const written = (path: string) => { const [first, ...rest] = path.split("."), language = rest.pop(); return `/words/${first === "words" ? `concept/${encodeURIComponent(rest.join("."))}` : `text/${encodeURIComponent([first, ...rest].join("."))}`}#${language}`; };     // where a word or a fixed text is changed
const compare = (desk: Desk, { kind, id }: Piece, from: number, to: number) => desk.call<Compared>("version_compare", { kind, card: id, from, to });

export default function Versions() {
  const [kind, id] = useRest();
  return <Screen name="versions" load={async desk => {
    if (!kind || !id) { await desk.visit("/history"); return null; }
    const piece = { kind, id }, data = await desk.call<List>("version_list", { kind, card: id }), all = data.versions, asked = new URLSearchParams(location.search), has = (n: number) => all.some(v => v.version === n);
    let from = Number(asked.get("from")), to = Number(asked.get("to"));
    if (!has(from) || !has(to)) { from = all[1]?.version ?? 0; to = all[0].version; }
    const [halted, effect, compared] = await Promise.all([["article", "topic", "product", "reason", "action"].includes(kind) && !data.removed ? stops(desk, kind, id) : null, desk.call<Effect>("quality_effect", { kind, card: id }),
      all.length > 1 && from !== to ? compare(desk, piece, from, to).catch((e: Error) => e.message) : null]);
    return { piece, data, from, to, halted, effect, compared };
  }}>{(desk, all) => all && <History desk={desk} {...all} />}</Screen>;
}

type All = { piece: Piece; data: List; from: number; to: number; halted: Awaited<ReturnType<typeof stops>> | null; effect: Effect; compared: Compared | string | null };
function History({ desk, piece, data, halted, effect, ...begin }: All & { desk: Desk }) {
  const { kind, id } = piece, all = data.versions;
  return <>
    <Head desk={desk} piece={piece} data={data} halted={halted} />
    {data.organised.map(o => <div key={o.says} className="notice"><p>{o.says}</p><To className="button" href={`/versions/${o.to.kind}/${encodeURIComponent(o.to.id)}`}>See its versions</To></div>)}
    <Rows desk={desk} piece={piece} all={all} />
    <section className="panel"><h2>From one version to another</h2>{all.length < 2 ? <p className="note">There is only one version.</p> : <Two desk={desk} piece={piece} all={all} {...begin} />}</section>
    {(kind !== "document" || id.startsWith("words.")) && <section className="panel"><h2>How we know whether it helped</h2><p>The same phrases are repeated with both versions.</p><p className="note">They show which topic opens, with the same model and the same program. A difference of one or two phrases, or a small part of them, counts as the same.</p></section>}
    {effect.sides && <Around sides={effect.sides} version={effect.version} whole={effect.whole} />}
    {data.control && <Control desk={desk} piece={piece} />}
  </>;
}

function Head({ desk, piece: { kind, id }, data, halted }: { desk: Desk; piece: Piece; data: List; halted: All["halted"] }) {
  const stop = useStopper(desk, kind, id, halted ?? "");
  return <>
    <div>
      <nav className="crumbs" aria-label="Where you are">{kind === "document" ? <To href="/words">Words and texts</To> : <To href="/content">Content</To>}{data.removed ? <span>{data.name}</span> : <To href={kind === "document" ? written(id) : `/content/${kind}/${encodeURIComponent(id)}`}>{data.name}</To>}</nav>
      <div className="head"><div><h1>What has changed and whether it helped</h1><p>{data.name}</p><p className="note">{sort(kind)}. {data.department}{data.removed && ". Customers do not get it now"}</p></div><To className="button" href="/history">All the publications</To>{halted !== null && stop.button && <div className="row">{stop.button}</div>}</div>
    </div>
    {halted !== null && stop.node}
  </>;
}

function Rows({ desk, piece: { kind, id }, all }: { desk: Desk; piece: Piece; all: Version[] }) {
  const [whole, setWhole] = useState(false), { busy, run, wrong, failed } = useAct(), box = useRef<HTMLElement>(null), after = useAfter(), shown = whole ? all : all.slice(0, FIRST);
  useEffect(() => { if (failed) box.current?.querySelector(".wrong")?.scrollIntoView({ block: "center" }); }, [failed]);
  const back = (version: number) => run(async () => { const made = await desk.call("version_restore", { kind, card: id, version }); await desk.visit(`/drafts/${made.id}`, { kind: made.kind, card: made.card }); });
  const helped = ({ helped: h }: Version) => { const said = h.why ?? (h.n ? `${h.before} right before, ${h.after} now, of the same ${many(h.n, "phrase")}. ${h.model}` : ""), tag = <span className={HELPED[h.state][1]}>{HELPED[h.state][0]}</span>; return said ? <div>{tag}<p className="note">{said}</p></div> : tag; };
  return <section className="panel" ref={box}>{wrong}<div className="stack">
    <Table cls="versions" heads={["Version", "What changed", "Who", "Found", "Did it help?", ""]} rows={shown.map(v => { const who = <><p>{v.who}</p>{v.asked.map(x => <p key={x} className="note">{x}.</p>)}<InVersion all={v.review} />{v.draft && <To href={`/reviews/${v.draft}`}>See the change</To>}</>, what = <p>{v.what.join(", ")}</p>; return { key: v.version, cells: [
      <><div className="row"><b>Version {v.version}</b>{v.in_use ? <span className="tag good">In use</span> : v.removed && <span className="tag bad">Removed</span>}</div><span className="note">{moment(v.at)}</span></>,
      v.reason ? <div key="what">{what}<p className="note">“{v.reason}”</p></div> : what, v.asked.length || v.review.length || v.draft ? <div key="who">{who}</div> : who,
      v.found ? <div key="found"><p>{v.found.right} of {v.found.n}</p><p className="note">{v.found.model}, {moment(v.found.at)}</p></div> : <span className="note">Not tested</span>, helped(v),
      !v.in_use && (v.same ? <span className="note">It says the same as the one in use</span> : v.back && <button type="button" disabled={busy} aria-label={`Go back to version ${v.version}`} onClick={() => back(v.version)}>Go back to this one</button>)] }; })} />
    {shown.length < all.length && <button type="button" onClick={() => { setWhole(true); desk.say(many(all.length, "version")); after(() => box.current?.querySelectorAll("tbody tr")[FIRST].querySelector<HTMLElement>("a, button")?.focus()); }}>Show all {all.length}</button>}
  </div></section>;
}

function Two({ desk, piece, all, ...begin }: { desk: Desk; piece: Piece; all: Version[]; from: number; to: number; compared: All["compared"] }) {
  const [pair, setPair] = useState({ from: begin.from, to: begin.to }), [seen, setSeen] = useState({ got: begin.compared, ...pair }), turn = useRef(0);
  async function look(next: typeof pair) {
    const now = ++turn.current; setPair(next); desk.move(`/versions/${piece.kind}/${encodeURIComponent(piece.id)}`, next);
    if (next.from === next.to) return setSeen({ got: null, ...next });
    const got = await compare(desk, piece, next.from, next.to).catch((e: Error) => e.message);
    if (now !== turn.current || !desk.alive()) return;
    setSeen({ got, ...next }); desk.say(typeof got === "string" ? got : `From version ${next.from} to version ${next.to}: ${many(got.changes.length, "change")}`);
  }
  const pick = (name: "from" | "to", label: string) => <label className="field">{label}<select value={pair[name]} onChange={e => look({ ...pair, [name]: Number(e.target.value) })}>{all.map(v => <option key={v.version} value={v.version}>Version {v.version}{v.in_use ? ", in use" : v.removed && ", removed"}</option>)}</select></label>;
  const { got, from, to } = seen;
  return <>
    <div className="row filters">{pick("from", "From")}{pick("to", "To")}</div>
    <div className="stack">{!got ? <p className="note">Choose two different versions.</p> : typeof got === "string" ? <><p className="notice bad">{got}</p><button type="button" onClick={() => look(pair)}>Try again</button></> : <>
      {got.changes.length ? got.changes.map(c => <div key={c.name} className="stack tight"><h3>{c.name}</h3><div className="versus"><div><h4>Version {from}</h4><Marked all={c.before} tag="del" /></div><div><h4>Version {to}</h4><Marked all={c.after} tag="ins" /></div></div></div>) : <p>They say the same.</p>}
      {!["topic", "department", "document"].includes(piece.kind) && <><h3>By country</h3><Facts rows={got.countries.map(c => [c.name, <span key="state" className={COUNTRY[c.state][1]}>{COUNTRY[c.state][0]}</span>])} /></>}
    </>}</div>
  </>;
}

/** What happened with the piece in the conversations, before and after the version in use */
function Around({ sides: [before, after], version, whole }: Required<Effect>) {
  const figure = (side: Side, k: "opened" | "again" | "handed") => side.opened ? k === "opened" ? many(side.opened, "customer") : `${side[k]} of ${side.opened}` : "No data";
  return <section className="panel"><h2>In the conversations, before and after</h2><p className="note">Customers, in the {before.days} days before version {version} and in {whole ? `the ${after.days} days after` : after.days ? `the ${many(after.days, "day")} since. It is complete after ${before.days}` : "the hours since. It is too soon to compare"}.</p>
    <Table heads={["", "Before", "After"]} rows={([["opened", "Opened it"], ["again", "Asked about it again"], ["handed", "Passed to a person"]] as const).map(([k, name]) => ({ key: k, cells: [name, figure(before, k), figure(after, k)] }))} /><p>These figures may have changed for other reasons.</p></section>;
}

/** For independent control: the whole history in a file, and a finding for whoever is in charge of the piece */
function Control({ desk, piece: { kind, id } }: { desk: Desk; piece: Piece }) {
  const { file, wrong } = useExporter(desk, { what: "piece", kind, card: id }, "Export its history"), [text, setText] = useState(""), [sent, setSent] = useState(false), act = useAct(), box = useRef<HTMLElement>(null);
  useEffect(() => { if (act.failed) box.current?.querySelector("textarea")?.focus(); }, [act.failed]);
  const send = () => act.run(async () => { await desk.call("trace_remark", { kind, card: id, text, finding: true }); setText(""); setSent(true); desk.say("The finding is sent."); });
  return <section className="panel" ref={box}><h2>Independent control</h2><p className="note">The file has every version, who wrote and signed it, on what evidence and with which tests.</p>{file}
    <Area label="Note a finding about this piece" rows={3} value={text} set={setText} /><div className="row"><button type="button" disabled={act.busy} onClick={send}>Send the finding</button></div><p className="note">{sent && "Sent. Its owner finds it in “To look at”, and nothing changes by itself."}</p>{act.failed ? act.wrong : wrong}</section>;
}
