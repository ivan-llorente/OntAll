"use client";
// One person, /access/<person>: their permissions and what can be done with them.
import { type ReactNode, useEffect, useRef, useState } from "react";
import { Screen, useRest } from "@/frame/screen";
import type { Desk } from "@/lib/desk";
import { and, capital, many } from "@/lib/words";
import { useExporter } from "@/parts/exporter";
import { Area, Facts, Fold, useAfter } from "@/parts/parts";
import { To } from "@/parts/to";
import { type Again, AllAsked, begin, Day, day, type Got, type Names, type Noted, type Pending, Places, type Request, Review, Rows, type Scope, Told, used, useSend, where } from "../shared";

type Permission = Partial<Record<Scope, string[]>> & { id: number; name: string; says: string; where: string[]; limits: Scope[]; state: string; deputy_of?: string; from: string; until?: string; given_by: string; accepted_by?: string; reason?: string; used: number | null; last?: string };
type Person = {
  name: string; department?: string; roles: string[]; teams: Record<string, { name: string; says: string }>; active: boolean; own: boolean; give: boolean; audit: boolean; here: boolean; decides?: string; deputies: string[]; today: string; last_day: string; names: Names; keys: { id: string; name: string; limits: Scope[] }[]; others: { id: string; name: string }[];
  permissions: Permission[]; ended: { name: string; says: string; from: string; until?: string }[]; requests: Request[]; review?: Pending; record: Noted[] };
type Common = { desk: Desk; id: string; d: Person; again: Again };

export default function One() {
  const [id] = useRest();
  return <Screen name="access" exact={false} load={desk => desk.call<Person>("access_get", { person: id })}>{(desk, first) => <Theirs desk={desk} id={id} first={first} />}</Screen>;
}

function Theirs({ desk, id, first }: { desk: Desk; id: string; first: Person }) {
  const [d, setData] = useState(first), [told, setTold] = useState<Got>(), [turn, setTurn] = useState(0), h1 = useRef<HTMLHeadingElement>(null), said = useRef<HTMLDivElement>(null), after = useAfter(), { file, wrong } = useExporter(desk, { what: "person", person: id }, "Export their permissions");
  const again: Again = async got => {
    const now = await desk.call<Person>("access_get", { person: id });
    if (!desk.alive()) return;
    setData(now); setTold(got); setTurn(t => t + 1); after(() => { h1.current?.focus({ preventScroll: true }); said.current?.scrollIntoView({ block: "nearest" }); });
    if (!got) desk.say("This is how it is now.");
  };
  const common = { desk, id, d, again }, waits = `It is asked for, and ${d.decides ?? "nobody"} decides.`, doing: Way[] = [];
  if (d.give && d.active) doing.push({ name: "Give a permission", cls: "main", inside: <Give {...common} /> });
  if (d.others.length && d.permissions.some(p => p.state !== "suspended" && !p.deputy_of)) doing.push({ name: "Name a deputy", says: `While ${d.name} is away, somebody else signs, with the same permissions or fewer. ${d.name} keeps theirs. When it ends, it ends by itself.`, inside: <Deputy {...common} /> });
  if (d.give) doing.push(d.active
    ? { name: "Suspend now", cls: "danger", says: "It is immediate, and nobody has to accept it. What they could sign is asked of others, and what they signed and is not published yet does not count any more.", inside: <Reason {...common} action="access_suspend" given={{ person: id }} does="Suspend now" cls="danger" /> }
    : { name: "Let them in again", says: waits, inside: <Reason {...common} action="access_resume" given={{ person: id }} does="Ask for it" /> });
  return <div className="stack wide">
    <nav className="crumbs" aria-label="Where you are"><To href="/access">Access</To></nav>
    <div className="head"><div><h1 ref={h1} tabIndex={-1}>{d.name}</h1><p className="note">{d.deputies.length ? `Deputy: ${and(d.deputies)}` : "Deputy: not assigned"}. {d.here ? `${d.decides} decides on their permissions.` : d.decides ? `${d.decides} decides on their permissions, outside this page.` : "Nobody is responsible for them."}</p></div>{!d.active && <span className="tag bad">Suspended</span>}</div>
    {d.own && <p className="notice">These are your own permissions. Somebody else who gives access has to change them.</p>}
    <div ref={said}><Told got={told} /></div>
    {!!doing.length && <div className="stack" key={`ways ${turn}`}><Ways all={doing} /></div>}
    <AllAsked key={`asked ${turn}`} all={d.requests} desk={desk} again={again} today={d.today} alone />
    {d.review && <Review key={`review ${turn}`} r={d.review} names={d.names} desk={desk} again={again} today={d.today} alone />}
    <section className="panel" key={`team ${turn}`}><h2>Their department</h2>
      {d.department ? <><p><To href={`/content/department/${encodeURIComponent(d.department)}`}>{d.teams[d.department]?.name ?? d.department}</To></p><p className="note">{d.teams[d.department]?.says}</p></> : <p className="note">Nobody has said which one it is.</p>}
      {d.give && d.active && <Ways all={[{ name: "Change their department", says: waits, inside: <Move {...common} /> }]} />}</section>
    <section className="panel" key={`theirs ${turn}`}><h2>Their permissions</h2>{d.permissions.length ? <ul className="rows">{d.permissions.map(p => <Has key={p.id} p={p} {...common} />)}</ul> : <p className="note">They have none now.</p>}</section>
    {!!d.ended.length && <Fold title={`${many(d.ended.length, "permission")} that ended or ${d.ended.length === 1 ? "was" : "were"} not accepted`}><ul className="rows">{d.ended.map((p, n) => <li key={n}>{p.name}: {p.says}. From {day(p.from)}{p.until && ` until ${day(p.until)}`}.</li>)}</ul></Fold>}
    <section className="panel"><h2>Their record</h2>{d.record.length ? <Rows all={d.record} /> : <p className="note">Nobody has changed their permissions yet.</p>}</section>
    {d.audit && <div className="stack tight">{file}{wrong}</div>}
  </div>;
}

/** Buttons that open what they need below them */
type Way = { name: string; label?: string; cls?: string; says?: string; inside: ReactNode };
function Ways({ all }: { all: Way[] }) {
  const [open, setOpen] = useState<string[]>([]), panels = useRef<HTMLDivElement>(null), after = useAfter();
  const toggle = (name: string) => { const opens = !open.includes(name); setOpen(opens ? [...open, name] : open.filter(x => x !== name)); if (opens) after(() => document.getElementById(panel(name))?.querySelector<HTMLElement>("input, select, textarea")?.focus()); };
  const panel = (name: string) => `${all.map(w => w.label ?? w.name).join()} ${name}`.replace(/\W+/g, "-");
  return <><div className="row" ref={panels}>{all.map(w => <button key={w.name} type="button" className={w.cls} aria-label={w.label} aria-expanded={open.includes(w.name)} onClick={() => toggle(w.name)}>{w.name}</button>)}</div>
    {all.map(w => <div key={w.name} id={panel(w.name)} className="stack boxed" hidden={!open.includes(w.name)}>{w.says && <p className="note">{w.says}</p>}{w.inside}</div>)}</>;
}

function Reason({ desk, again, action, given, does, cls = "main" }: Common & { action: string; given: object; does: string; cls?: string }) {
  const { busy, send, wrong } = useSend(desk, again), [reason, setReason] = useState("");
  return <><Area label="Reason" value={reason} set={setReason} /><div className="row"><button type="button" className={cls} disabled={busy} onClick={() => send(action, { ...given, reason })}>{does}</button></div>{wrong}</>;
}

function Move({ desk, id, d, again }: Common) {
  const { busy, send, wrong } = useSend(desk, again), now = d.department ?? "", [to, setTo] = useState(now), [reason, setReason] = useState("");
  return <><label className="field">Department<select value={to} onChange={e => setTo(e.target.value)}><option value="">None</option>{Object.entries(d.teams).map(([k, t]) => <option key={k} value={k}>{t.name}</option>)}</select></label>
    {to && to !== now && <p className="said-text" aria-live="polite">{d.teams[to].says}</p>}<Area label="Reason" value={reason} set={setReason} />
    <div className="row"><button type="button" className="main" disabled={busy || to === now} onClick={() => send("access_move", { person: id, department: to || null, reason })}>Ask for it</button></div>{wrong}</>;
}

function Has({ p, ...common }: Common & { p: Permission }) {
  const { d } = common, says = `It is asked for, and ${d.decides ?? "nobody"} decides.`, label = (name: string) => `${name}: ${p.name}, ${p.where.join("; ")}`, given = { permission: p.id };
  const ways: Way[] = !d.give ? [] : [p.state === "suspended" ? { name: "Use it again", label: label("Use it again"), says, inside: <Reason {...common} action="access_resume" given={given} does="Ask for it" /> } : { name: "Reduce", label: label("Reduce"), says, inside: <Reduce p={p} {...common} /> },
    { name: "Remove", label: label("Remove"), says, inside: <Reason {...common} action="access_remove" given={given} does="Ask to remove it" /> }];
  const rows: [string, ReactNode][] = [["Lets them", `${capital(p.says)}.`], ["Dates", `From ${day(p.from)}${p.until ? ` until ${day(p.until)}, that day included` : ", without an end"}`], ["Origin", p.given_by === "Loaded with the company" ? p.given_by : `Asked for by ${p.given_by}${p.accepted_by ? `, accepted by ${p.accepted_by}` : ""}`]];
  if (p.reason) rows.push(["Why", p.reason]);
  return <li className="stack tight">
    <div className="row"><h3>{p.name}</h3>{p.deputy_of && <span className="tag">Deputy of {p.deputy_of}</span>}{p.state === "suspended" ? <span className="tag bad">Suspended</span> : p.state === "not begun" && <span className="tag wait">Not begun</span>}</div>
    <Facts rows={[...rows, ["Use", used(p)]]} />{!!ways.length && <Ways all={ways} />}
  </li>;
}

function Reduce({ p, d, desk, again }: Common & { p: Permission }) {
  const { busy, send, wrong } = useSend(desk, again), [less, setLess] = useState(() => begin(p.limits, p)), [until, setUntil] = useState(p.until ?? ""), [reason, setReason] = useState("");
  return <><Places names={d.names} limits={p.limits} now={p} chosen={less} set={setLess} /><Day label="Until" min={d.today} max={p.until || d.last_day} value={until} set={setUntil} /><Area label="Reason" value={reason} set={setReason} />
    <div className="row"><button type="button" className="main" disabled={busy} onClick={() => send("access_reduce", { permission: p.id, ...where(less), until, reason })}>Ask to reduce it</button></div>{wrong}</>;
}

type Seen = { problem?: string; says: string[]; decides?: string; here: boolean };
/** What saving it would do, asked to the server each time that something changes. `ok`: it can be sent */
function useTrying(desk: Desk, given: object): { ok: boolean; node: ReactNode } {
  const now = JSON.stringify(given), first = useRef(now), [seen, setSeen] = useState<{ of: string; got?: Seen; failed?: string } | null>(null);
  useEffect(() => {
    if (now === first.current) return;
    let on = true;
    desk.call<Seen>("access_preview", JSON.parse(now)).then(got => on && setSeen({ of: now, got }), e => on && setSeen({ of: now, failed: e.message }));
    return () => { on = false; };
  }, [desk, now]);
  const got = seen?.got;
  return { ok: seen?.of === now && !!got && !got.problem, node: <div className="stack tight" aria-live="polite">{seen?.failed ? <p className="wrong">{seen.failed}</p> : got?.problem ? <p className={/not allow/.test(got.problem) ? "notice bad" : "note"}>{got.problem}</p>
    : got && <>{got.says.map(x => <p key={x} className="said-text">{x}</p>)}<p className="note">{got.decides ? `It waits until ${got.decides} accepts it${got.here ? "" : ", outside this page"}.` : "Nobody is responsible for them, so nobody can accept it."}</p></>}</div> };
}

function Give({ desk, id, d, again }: Common) {
  const { busy, send, wrong } = useSend(desk, again), [key, setKey] = useState(""), [chosen, setChosen] = useState({}), [from, setFrom] = useState(d.today), [until, setUntil] = useState(""), [reason, setReason] = useState("");
  const limits = d.keys.find(k => k.id === key)?.limits, given = { person: id, key, ...where(chosen), from, until }, { ok, node } = useTrying(desk, { ...given, key: key || undefined });
  return <>
    <label className="field">What<select value={key} onChange={e => { setKey(e.target.value); setChosen(begin(d.keys.find(k => k.id === e.target.value)?.limits ?? [])); }}><option value="">Choose one</option>{d.keys.map(k => <option key={k.id} value={k.id}>{k.name}</option>)}</select></label>
    <div className="stack">{limits && <Places names={d.names} limits={limits} chosen={chosen} set={setChosen} />}</div>
    <div className="row"><Day label="From" min={d.today} value={from} set={setFrom} /><Day label="Until, a year at most" min={d.today} max={d.last_day} value={until} set={setUntil} /></div>
    <Area label="Reason" value={reason} set={setReason} />{node}
    <div className="row"><button type="button" className="main" disabled={busy || !ok} onClick={() => send("access_give", { ...given, reason })}>Ask for it</button></div>{wrong}
  </>;
}

function Deputy({ desk, id, d, again }: Common) {
  const theirs = d.permissions.filter(p => p.state !== "suspended" && !p.deputy_of), { busy, send, wrong } = useSend(desk, again), [deputy, setDeputy] = useState(""), [permissions, setPermissions] = useState(() => theirs.map(p => p.id)), [from, setFrom] = useState(d.today), [until, setUntil] = useState(""), [reason, setReason] = useState("");
  const given = { person: id, deputy, permissions, from, until }, { ok, node } = useTrying(desk, given);
  return <>
    <label className="field">Who signs meanwhile<select value={deputy} onChange={e => setDeputy(e.target.value)}><option value="">Choose one</option>{d.others.map(p => <option key={p.id} value={p.id}>{p.name}</option>)}</select></label>
    <fieldset><legend>With which permissions</legend>{theirs.map(p => <label key={p.id} className="check"><input type="checkbox" checked={permissions.includes(p.id)} onChange={e => setPermissions(theirs.map(x => x.id).filter(x => x === p.id ? e.target.checked : permissions.includes(x)))} />{p.name}: {p.where.join("; ")}</label>)}</fieldset>
    <div className="row"><Day label="From" min={d.today} value={from} set={setFrom} /><Day label="Until, that day included" min={d.today} max={d.last_day} value={until} set={setUntil} /></div>
    <Area label="Reason" value={reason} set={setReason} />{node}
    <div className="row"><button type="button" className="main" disabled={busy || !ok} onClick={() => send("access_cover", { ...given, reason })}>Ask for it</button></div>{wrong}
  </>;
}
