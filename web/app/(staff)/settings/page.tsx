"use client";
// The settings: the rules that the system works with, /settings. Choosing a value saves nothing: it goes to "Your changes", and from there to
// whoever signs it. What each change does, and whether it can be, is written by the server.
import { type ReactNode, useEffect, useRef, useState } from "react";
import { Screen } from "@/frame/screen";
import type { Desk, Refused } from "@/lib/desk";
import { and, many, when } from "@/lib/words";
import { Facts, Wrong } from "@/parts/parts";

type Choice = { label: string; value: unknown; now: boolean };
type Setting = { key: string; name: string; says?: string; used: boolean; starts: string | null; waits?: number; choices: Choice[] };
type Change = { key: string; name: string; from: string; to: string; says: string; back?: boolean; before?: unknown };
type Signers = { names: string[]; why?: string };
type Request = { id: number; title: string; by: string; at: string; reason: string; signers: Signers; changes: Change[]; can: boolean; mine: boolean };
type Entry = { by: string; signed_by: string; at: string; reason: string; changes: Change[] };
type All = { can: boolean; groups: { name: string; says?: string; settings: Setting[] }[]; pending: Request[]; history: Entry[] };
type Preview = { changes: Change[]; problems: string[]; careful?: string; signers: { of?: string; why?: string } };

const FIXED = ["Whoever edited a change never signs it.", "The AI never signs or recommends approving.", "One person is enough to stop something.", "The gate always checks an action before it runs.", "Every change of settings stays in the history."];
const OPEN = 5;      // changes of the history that are seen without opening the rest
const same = (a: unknown, b: unknown) => JSON.stringify(a) === JSON.stringify(b);
const id = (key: string) => `s-${key.replaceAll(".", "-")}`;
const find = (data: All, key: string) => data.groups.flatMap(g => g.settings).find(s => s.key === key)!;

export default () => <Screen name="settings" load={desk => desk.call<All>("settings_get")}>{(desk, first) => <Settings desk={desk} first={first} />}</Screen>;

function Settings({ desk, first }: { desk: Desk; first: All }) {
  const [data, setData] = useState(first), [chosen, setChosen] = useState<Record<string, Choice>>({}), [reason, setReason] = useState(""), [wrong, setWrong] = useState<Refused | string>(""), [sending, setSending] = useState(false);
  const [seen, setSeen] = useState<{ of: object; got?: Preview; failed?: string } | null>(null), [again, setAgain] = useState(0);      // what the server says of what is chosen
  const mine = useRef<HTMLElement>(null), title = useRef<HTMLHeadingElement>(null), pending = useRef<HTMLHeadingElement>(null), why = useRef<HTMLTextAreaElement>(null), focus = useRef<"pending" | "title" | null>(null);
  const signs = first.pending.some(r => r.can), n = Object.keys(chosen).length, preview = seen?.of === chosen ? seen : null, signers = preview?.got?.signers;     // whoever comes to sign finds it first
  const changes = () => Object.fromEntries(Object.entries(chosen).map(([key, c]) => [key, c.value]));

  useEffect(() => { if (focus.current) (focus.current === "title" ? title : pending).current?.focus(); focus.current = null; });
  useEffect(() => {
    if (!Object.keys(chosen).length) return;
    let on = true;
    desk.call<Preview>("setting_preview", { changes: changes() }).then(got => on && setSeen({ of: chosen, got }), e => on && setSeen({ of: chosen, failed: e.message }));
    return () => { on = false; };
  }, [chosen, again]);      // `changes` comes from `chosen`

  function choose(key: string, choice: Choice) {
    const { [key]: _, ...rest } = chosen;
    setChosen(choice.now ? rest : { ...rest, [key]: choice }); setWrong("");
  }
  /** Over new data, what was chosen stays, unless it is already so or it waits */
  function renew(got: All, keep = true) {
    const left = keep ? Object.entries(chosen).flatMap(([key, c]) => { const s = find(got, key), now = s.choices.find(x => same(x.value, c.value)); return !now || now.now || s.waits ? [] : [[key, now] as const]; }) : [];
    setData(got); setChosen(Object.fromEntries(left)); return left.length;
  }
  async function reload() {
    try { const got = await desk.call<All>("settings_get"); if (!desk.alive()) return; setWrong(""); focus.current = renew(got) ? "title" : "pending"; desk.say("This is how it is now."); } catch (e) { setWrong(e as Refused); }
  }
  async function ask() {
    if (!reason.trim()) { setWrong("Say why. Whoever signs will read it, and it stays in the history."); return why.current?.focus(); }
    setSending(true); setWrong("");
    try {
      const got = await desk.call<All>("setting_ask", { changes: changes(), reason });
      if (desk.alive()) { renew(got, false); setReason(""); focus.current = "pending"; desk.say("Asked for. It waits for a signature."); }
    } catch (e) { setWrong(e as Refused); }
    setSending(false);
  }
  const decided = (got: All, says: string) => { renew(got); focus.current = "pending"; desk.say(says); };

  const waiting = <section className="panel" key="waiting">
    <h2 ref={pending} tabIndex={-1}>Pending</h2>
    {data.pending.length ? <ul className="rows">{data.pending.map(r => <Waiting key={r.id} r={r} desk={desk} decided={decided} reload={reload} />)}</ul> : <p className="note">Nothing waits for a signature.</p>}
  </section>;
  const entry = (r: Entry, k: number) => <li key={k} className="stack tight">
    {r.changes.map(c => { const s = find(data, c.key); return <div key={c.key} className="row">
      <p><b>{c.name}. </b>From «{c.from}» to «{c.to}»</p>
      {c.back && data.can && <button type="button" disabled={!!s.waits} onClick={() => { choose(c.key, s.choices.find(x => same(x.value, c.before))!); mine.current?.scrollIntoView(); title.current?.focus({ preventScroll: true }); }}>{`Go back to «${c.from}»`}</button>}
    </div>; })}
    <p className="quote">{r.reason}</p>
    <p className="note">Proposed by {r.by} and signed by {r.signed_by}, {when(r.at)}</p>
  </li>;

  return <>
    <div className="head"><div><h1>Settings</h1><p className="note">The rules that the system works with. You can change them without touching the code.</p></div></div>
    {!data.can && <div className="notice"><p>You can read the settings. Risk and compliance changes them.</p></div>}
    <div className="columns settings">
      <div className="stack wide">{data.groups.map(g => <section key={g.name} className="panel">
        <h2>{g.name}</h2>{g.says && <p className="note">{g.says}</p>}
        <ul className="rows">{g.settings.map(s => <One key={s.key} s={s} can={data.can} chosen={chosen[s.key]} choose={c => choose(s.key, c)} />)}</ul>
      </section>)}</div>
      <aside className="stack wide">
        {signs && waiting}
        {data.can && <section className="panel" id="your-changes" ref={mine}>
          <h2 ref={title} tabIndex={-1}>Your changes</h2>
          {!n && <p className="note">You have not changed anything.</p>}
          <div className="stack" aria-live="polite" hidden={!n}>
            {preview?.got && <>
              {preview.got.changes.map(c => <div key={c.name} className="stack tight"><p><b>{c.name}. </b>From «{c.from}» to «{c.to}»</p><p className="note">{c.says}</p></div>)}
              {preview.got.problems.map(x => <div key={x} className="notice bad"><p>{x}</p></div>)}
              {preview.got.careful && <div className="notice"><p>{preview.got.careful}</p></div>}
              <p className="note">It applies to what is asked for from now on. What is already waiting for a signature keeps the earlier rule.</p>
              {signers!.of ? signers!.why && <p className="note">{signers!.why}</p> : <div className="notice bad"><p>Nobody else can sign it. Ask the access administrator for another person.</p></div>}
            </>}
            {preview?.failed && <><p className="wrong">{preview.failed}</p><button type="button" onClick={() => setAgain(again + 1)}>Try again</button></>}
          </div>
          {n > 0 && <div className="stack">
            <label className="field">Reason<textarea ref={why} rows={3} maxLength={2000} value={reason} onChange={e => setReason(e.target.value)} /></label>
            <Failed wrong={wrong} reload={reload} />
            <div className="row">
              <button type="button" className="main" disabled={sending || !signers?.of || !!preview?.got?.problems.length} onClick={ask}>{signers?.of ? `Ask for the signature of ${signers.of}` : "Ask for a signature"}</button>
              <button type="button" onClick={() => { setChosen({}); setReason(""); setWrong(""); focus.current = "title"; desk.say("Discarded."); }}>Discard</button>
            </div>
          </div>}
        </section>}
        {!signs && waiting}
        <section className="panel"><div className="stack boxed"><h2>What cannot be changed</h2><ul>{FIXED.map(x => <li key={x}>{x}</li>)}</ul></div></section>
        <section className="panel">
          <h2>History</h2>
          {data.history.length ? <ul className="rows">{data.history.slice(0, OPEN).map(entry)}</ul> : <p className="note">Nobody has changed a setting yet.</p>}
          {data.history.length > OPEN && <details className="fold"><summary>{data.history.length - OPEN} earlier</summary><ul className="rows">{data.history.slice(OPEN).map(entry)}</ul></details>}
        </section>
      </aside>
    </div>
    {n > 0 && <div className="foot"><span>{many(n, "change")} not sent yet</span><button type="button" onClick={() => { mine.current?.scrollIntoView(); why.current?.focus({ preventScroll: true }); }}>See your changes</button></div>}
  </>;
}

/** What the server said no to. If somebody changed it meanwhile, how to see it */
const Failed = ({ wrong, reload }: { wrong: Refused | string; reload: () => void }) => <Wrong>{typeof wrong === "string" ? wrong : <>{wrong.message}{wrong.status === 409 && <> <button type="button" onClick={reload}>See how it is now</button></>}</>}</Wrong>;

const One = ({ s, can, chosen, choose }: { s: Setting; can: boolean; chosen?: Choice; choose: (c: Choice) => void }) => <li className="setting">
  <div className="stack tight">
    <div className="row"><h3 id={id(s.key)}>{s.name}</h3>{!s.used && <span className="tag">Not used yet</span>}</div>
    {s.says && <p className="note">{s.says}</p>}
  </div>
  <div className="stack tight">
    <div className="tabs choices" role="group" aria-labelledby={id(s.key)}>{s.choices.map(c => <button key={c.label} type="button" aria-pressed={c.now} className={c === chosen ? "next" : undefined} disabled={!can || !!s.waits} onClick={() => choose(c)}>{c.label}</button>)}</div>
    {s.starts !== null && <p className="note">Starts at {s.starts}</p>}
    {!!s.waits && <p className="small"><a href={`#request-${s.waits}`}>It waits for a signature</a></p>}
    {chosen && <p className="note">You have chosen «{chosen.label}». It is not sent yet.</p>}
  </div>
</li>;

function Waiting({ r, desk, decided, reload }: { r: Request; desk: Desk; decided: (got: All, says: string) => void; reload: () => void }) {
  const [open, setOpen] = useState<"reject" | "sure" | null>(null), [sure, setSure] = useState(""), [reason, setReason] = useState(""), [wrong, setWrong] = useState<Refused | string>(""), [busy, setBusy] = useState(false);
  const box = useRef<HTMLLIElement>(null), focus = useRef("");
  useEffect(() => { if (focus.current && !busy) { box.current?.querySelector<HTMLElement>(focus.current)?.focus(); focus.current = ""; } });
  async function act(name: string, body: object, says: string) {
    setBusy(true); setWrong("");
    try {
      const got = await desk.call<All & { sure?: string }>(name, { id: r.id, ...body });
      if (!desk.alive()) return;
      if (got.sure) { setSure(got.sure); setOpen("sure"); focus.current = "[data-at=yes]"; } else decided(got, says);
    } catch (e) { setWrong(e as Refused); }
    setBusy(false);
  }
  const press = (text: ReactNode, run: () => void, at?: string, cls?: string) => <button type="button" className={cls} data-at={at} disabled={busy} onClick={run}>{text}</button>;
  return <li className="stack tight decide" id={`request-${r.id}`} ref={box}>
    <h3>{r.title}</h3>
    <p className="note">Proposed by {r.by}, {when(r.at)}. {r.signers.names.length ? `${and(r.signers.names)} can sign.` : "Nobody can sign it now."}</p>
    {r.changes.map(c => <div key={c.name} className="stack tight">{r.changes.length > 1 && <p><b>{c.name}</b></p>}<Facts rows={[["Now", c.from], ["After", c.to]]} /><p className="note">{c.says}</p></div>)}
    <p className="quote">{r.reason}</p>
    {r.signers.why && !!r.signers.names.length && <p className="note">{r.signers.why}</p>}
    {r.can ? <>
      <div className="row ways">{press("Approve", () => act("setting_decide", { decision: "approve" }, "Approved. It counts from now on."), "approve")}{press("Reject", () => { setOpen("reject"); focus.current = "textarea"; }, "reject")}</div>
      {open === "reject" && <div className="stack boxed">
        <label className="field">Why you reject it<textarea rows={2} maxLength={2000} value={reason} onChange={e => setReason(e.target.value)} /></label>
        <div className="row">{press("Reject it", () => act("setting_decide", { decision: "reject", reason }, "Rejected. Nothing has changed."))}{press("Cancel", () => { setOpen(null); focus.current = "[data-at=reject]"; }, undefined, "plain")}</div>
      </div>}
      {open === "sure" && <div className="stack boxed">
        <p>{sure}</p>
        <div className="row">{press("Approve and delete", () => act("setting_decide", { decision: "approve", sure: true }, "Approved. It counts from now on."), "yes", "danger")}{press("Cancel", () => { setOpen(null); focus.current = "[data-at=approve]"; }, undefined, "plain")}</div>
      </div>}
    </> : r.mine && <div className="row">{press("Withdraw it", () => act("setting_withdraw", {}, "Withdrawn. Nothing has changed."))}</div>}
    <Failed wrong={wrong} reload={reload} />
  </li>;
}
