"use client";
// How risky a change is and why, who can sign it, and what goes with it. The same in the draft that asks for the signature and in its review.
import { useState } from "react";
import type { Desk } from "@/lib/desk";
import { capital, or, when } from "@/lib/words";
import { Fold, useAct } from "./parts";
import { To } from "./to";

export type Signer = { who: string[]; keys: (keyof typeof AS)[]; signed?: string | null };
export type Reason = { level: string; text: string; name?: string; by?: string };
export type Together = { alone?: boolean; others: { id: number; title: string; state: string }[] };
export type Earlier = { ended_by: string; ended_at: string; reason: string };

const AS = { owner: "for the department", market: "for the countries", risk: "for Risk and compliance", language_reviewer: "as a reviewer of the language", actions: "as owner of actions" };
const WAITS: Record<string, string> = { in_review: "waiting for a signature", scheduled: "signed", published: "published" };
export const on = (d: string) => new Date(d).toLocaleDateString("en-GB", { day: "numeric", month: "long", year: "numeric", timeZone: "UTC" });

/** Who signs, a line for each one. While somebody can still decide, the server does not say who has */
export const Signers = ({ all }: { all: Signer[] }) => <ol>{all.map((s, n) => <li key={n}>{s.who.length ? or(s.who) : "Nobody can now"}, {s.keys.map(k => AS[k]).join(" or ")}{s.signed && <> <span className="tag good">Signed by {s.signed}</span></>}</li>)}</ol>;

/** The drafts that are published with this one */
export const Joined = ({ t }: { t?: Together }) => t && <div className="stack tight"><p>{t.others.every(x => x.state === "published") ? "It was published together with:" : "It is published together with:"}</p><ul>{t.others.map(x => <li key={x.id}><To href={`/reviews/${x.id}`}>{x.title}</To>, {WAITS[x.state] ?? "not sent"}</li>)}</ul></div>;

/** The same text was rejected before, and nothing new proves it */
export const Rejected = ({ all }: { all: Earlier[] }) => <>{all.map((r, n) => <p key={n} className="notice">The same text was rejected by {r.ended_by}, {when(r.ended_at)}, and there is no new source: “{r.reason}”</p>)}</>;

/** Why a change has that risk: the reasons, the most serious first, with the piece if there are several */
export function Reasons({ why, several }: { why: Reason[]; several: boolean }) {
  const list = (all: Reason[]) => <ul>{all.map((w, n) => <li key={n}>{capital(w.level)}: {w.text}{several && w.name && `, in ${w.name}`}{w.by && ` (${w.by})`}</li>)}</ul>;
  return why.length > 4 ? <div>{list(why.slice(0, 4))}<Fold title={`${why.length - 4} more`}>{list(why.slice(4))}</Fold></div> : list(why);
}

/** A form to raise the risk. Nobody can lower it */
export function Raise({ desk, id, levels, done }: { desk: Desk; id: number; levels: string[]; done: () => Promise<unknown> }) {
  const [level, setLevel] = useState(levels[0]), [why, setWhy] = useState(""), { busy, run, wrong } = useAct();
  if (!levels.length) return null;
  return <Fold title="I see more risk"><p className="note">A person can raise it. Nobody can lower it.</p>
    <form className="stack" onSubmit={e => { e.preventDefault(); run(async () => { await desk.call("draft_raise_risk", { id, risk: level, reason: why }); desk.say("The risk is higher now."); setWhy(""); await done(); }); }}>
      <label className="field narrow">Risk<select value={level} onChange={e => setLevel(e.target.value)}>{levels.map(x => <option key={x} value={x}>{capital(x)}</option>)}</select></label>
      <label className="field">Why it is higher<textarea rows={2} maxLength={2000} required value={why} onChange={e => setWhy(e.target.value)} /></label>{wrong}<div className="row"><button disabled={busy}>Raise the risk</button></div></form></Fold>;
}
