"use client";
// What happened inside a conversation: one row for each event, with who did it. The same list for the chat and for the experiments.
import { capital, words } from "@/lib/words";
import { To } from "./to";

export type Event = { kind: string } & Record<string, any>;      // each kind says something else
type Told = [by: "model" | "code" | "person" | "data", title: string, text?: string, tag?: [string, string] | null];

function told(e: Event): Told {
  const thing = e.action && `${capital(words(e.action))} on ${e.target}` + (Object.keys(e.parameters || {}).length ? `, ${Object.entries(e.parameters).map(([k, v]) => `${words(k)}: ${v}`).join(", ")}` : "");
  switch (e.kind) {
    case "topic": return [e.given ? "code" : "model", `${e.given ? "Gave already open" : "Opened"} the topic ${words(e.topic)}`, (e.cards || []).join(", ")];
    case "search": return ["model", `Looked for topics: ${e.words}`, (e.topics || []).join(", ")];
    case "sources": return ["model", e.used?.length ? `Says that it rests on: ${e.used.map((x: { id: string }) => x.id).join(", ")}` : "Does not say what it rests on", e.refused?.length ? `Not shown, because it had not opened them: ${e.refused.join(", ")}` : ""];
    case "data": return ["data", "Read the customer's data", (e.read || []).join(", ")];
    case "decision": return ["code", "Decided", `${thing}. Rule: ${words(e.rule)}${e.to ? `. Goes to ${words(e.to)}` : ""}`, [/^(needs|to)_/.test(e.result) ? "wait" : e.result === "allowed" ? "good" : "bad", capital(words(e.result || ""))]];
    case "done": return ["code", "Action done", thing, ["good", "Done"]];
    case "failed": return ["code", "Not done", `${thing}. It was read again, and it is not as it was asked for`, ["bad", "Not done"]];
    case "unknown": return ["code", "Not confirmed", `${thing}. The system did not answer. It will be read again`, ["wait", "Not known"]];
    case "news": return ["code", "Read again", "The data says how it ended", ({ done: ["good", "Done"], failed: ["bad", "Not done"], unknown: ["wait", "A person will check it"] } as Record<string, [string, string]>)[e.state]];
    case "no_answer": return ["person", "The identity service did not answer", "Simulated", ["bad", "No answer"]];
    case "handover": return ["code", e.waiting ? `Wrote a request for ${words(e.to)}` : `Passed to ${words(e.to)}`, `Reason: ${words(e.reason)}`, e.waiting ? ["wait", "The customer has to send it"] : null];
    case "sent": return ["person", `Sent the request to ${words(e.to)}`, "With its button. Now somebody has it"];
    case "said": return ["person", "Wrote", e.text];
    case "country": return ["code", e.market ? `They chose the country ${e.market}` : "Asked for the country", e.topic ? `${capital(words(e.topic))} is not the same in all of them` : ""];
    case "signals": return ["model", `Noticed: ${(e.signals || []).map(words).join(", ")}`, "It only points it out. Code decides what follows"];
    case "escalation": return ["code", e.how === "pass" ? "A rule passes it to a person" : "A rule offers a person", `${capital(words(e.rule))}. Team: ${words(e.to)}`];
    case "not_verified": return ["person", "Identity check failed", "Simulated", ["bad", "Failed"]];
    case "verified": return ["person", "Identity verified", "Simulated: a real channel gets it from the app", ["good", "Verified"]];
    case "error": return ["model", "The model failed", e.error, ["bad", "Error"]];
    default: return ["code", words(e.kind)];
  }
}

/** `cases`: with a link to the case that somebody has now */
export const Trace = (given: { all: Event[]; cases?: boolean }) => <ol className="trace"><Rows {...given} /></ol>;
export function Rows({ all, cases }: { all: Event[]; cases?: boolean }) {
  return all.map((e, n) => { const [by, title, text, tag] = told(e);
    return <li key={n}><span className={`by by-${by}`}>{capital(by)}</span><div><div className="row"><b>{title}</b>{tag && <span className={`tag ${tag[0]}`}>{tag[1]}</span>}</div>{text && <p>{text}</p>}
      {cases && (e.kind === "handover" && !e.waiting || e.kind === "sent") && <To className="small" href={`/cases/${encodeURIComponent(e.case)}`}>Open the case</To>}</div></li>; });
}
