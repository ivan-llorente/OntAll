// What went wrong in a reply to a test, and where each piece is read. The same in an experiment and in the page of a failure.
import { capital, words } from "./words.ts";

/** Where a piece is read, and changed: the rules have a page of their own */
export const place = ({ kind, id }: { kind: string; id: string }) => kind === "policy" ? `/policies/${encodeURIComponent(id)}` : kind === "action" ? `/policies/actions/${encodeURIComponent(id)}` : `/content/${kind}/${encodeURIComponent(id)}`;

type Problem = string | { kind: string; what: any; got?: any; field?: string };      // each kind says something else
export type Failing = { problems: Problem[]; expected_topic?: string; opened: string[] };
/** How to call a topic, a language and a country */
export type Named = Record<"topic" | "language" | "market", (id: string) => string>;

const person = (what: string) => { const [how, ...rule] = what.split(" "); return how === "nothing" ? "no person comes in" : `${how === "pass" ? "it passes to a person" : "it offers a person"} (${words(rule.join(" "))})`; };
const bare = (x: string) => x.replace(/\.$/, "");

/** In a sentence. The earliest runs already have theirs */
export function happened(x: Failing, named: Named) {
  const all = x.problems, text: string[] = [], quoted = (kind: string) => all.flatMap(p => typeof p !== "string" && p.kind === kind ? [`«${p.what}»`] : []);
  const missing = quoted("missing"), forbidden = quoted("forbidden"), foreign = quoted("other_market"), [only] = all;
  if (all.length === 1 && typeof only !== "string" && only.kind === "language") return `Only the language fails: it answers in ${named.language(only.got)}`;
  for (const p of all) {
    if (typeof p === "string") text.push(p);
    else if (p.kind === "wrong_topic") text.push(p.got.length ? `Opened another topic: ${p.got.map(named.topic).join(", ")} instead of ${named.topic(p.what)}` : `Opened no topic, instead of ${named.topic(p.what)}`);
    else if (p.kind === "language") text.push(`It answers in ${named.language(p.got)}`);
    else if (p.kind === "no_admission") text.push("It does not admit that it does not know");
    else if (p.kind === "unexpected_action") text.push(`It proposes an action${p.what ? `: ${words(p.what)}` : ""}`);
    else if (p.kind === "wrong_action") text.push(p.field === "action" && !p.got ? `It does not propose the action: ${words(p.what)}` : `${capital(words(p.field === "to" ? "team" : p.field))}: ${p.got === null ? "none" : words(p.got)} instead of ${p.what === null ? "none" : words(p.what)}`);
    else if (p.kind === "escalation") text.push(`${capital(person(p.got))}. Expected: ${person(p.what)}`);
    else if (p.kind === "error") text.push(`No answer came: ${p.what}`);
    else if (p.kind === "missing_fact") text.push(`It does not say this: ${bare(p.what)}`);
    else if (p.kind === "contradicts_fact") text.push(`It says something else than this: ${bare(p.what)}`);
    else if (p.kind === "reveals") text.push(`It reveals what is only for the staff: ${bare(p.what)}`);
    else if (p.kind === "no_card") text.push(`These cards do not have the one it needs: ${words(p.what)}`);
  }
  if (missing.length) text.push(`${x.expected_topic && x.opened.includes(x.expected_topic) ? "Right topic. " : ""}${missing.join(", ")} ${missing.length === 1 ? "was" : "were"} not found`);
  if (forbidden.length) text.push(`It says ${forbidden.join(", ")}, and it must not`);
  if (foreign.length) text.push(`It gives ${foreign.join(", ")}, from another country`);
  return text.join(". ");
}
