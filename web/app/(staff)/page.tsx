"use client";
// The home page of the portal, /: the two products, a rule that both follow, what waits for whoever is signed in and what the two share.
// Without a company (nothing is loaded yet) it says how to begin. It never calls the model.
import Link from "next/link";
import { type ReactNode, useState } from "react";
import { useFrame } from "@/frame/frame";
import { Screen } from "@/frame/screen";
import type { Desk } from "@/lib/desk";
import { and, many } from "@/lib/words";
import { Begin } from "@/parts/begin";
import { Choices } from "@/parts/parts";
import { Mark, nameOf, type Product, PRODUCTS } from "@/parts/product";

type Rule = { id: string; countries: { id: string; name: string; says: string }[]; assistant: string; flow: string; step: string };
type Portal = {
  counts: Record<"people" | "open" | "article" | "concept" | "policy" | "action", number>;
  /** Of this company or, if it has none, of another one as an example */ flows: { company: string; name: string; here: boolean; names: string[]; rule: Rule | null } | null;
  waiting: { product: Product; page: string; name: string; n: number }[] };

const ROWS: [string, Record<Product, string>][] = [      // the same questions, answered by each product
  ["What it is for", { assistant: "Customers ask, and get an answer or a change in their account.", flows: "Work that operations does today by hand, with emails and spreadsheets, gets to its end." }],
  ["How it begins", { assistant: "A customer writes in the chat.", flows: "Somebody of the team starts it for a customer, an email arrives, or it is the day." }],
  ["Who the customer is", { assistant: "The session of the chat says it, or the customer proves it.", flows: "The team vouches for them, or the flow asks for proof. Each step says when, and there may be no customer." }],
  ["What the model does", { assistant: "It understands the question and writes the answer with signed content.", flows: "It reads what arrives, such as an email. It chooses no step." }],
  ["When people come in", { assistant: "When it cannot close something, or a rule says so.", flows: "When a step is theirs, or somebody has to sign it." }]];
const SHARED: [string, string, (c: Portal["counts"]) => string, [string, string] | null][] = [      // name, what it is, how much there is, and [address, its page]
  ["The ontology", "What there is in your company and how it is linked: customers, orders, refunds.", c => many(c.concept, "concept"), ["topics", "Topic map"]],
  ["The rules", "What must always be so, with what each country says of its own.", c => many(c.policy, "rule"), ["policies", "Policies"]],
  ["The people", "Who may do, sign or see something, in which team and country.", c => `${c.people} people`, ["access", "Access"]],
  ["The gate", "The same code looks at every action before it runs. The model cannot skip it.", c => `${many(c.action, "action")} of the assistant, and each step of a flow`, null]];

export default function Home() {
  return <Screen name="home" kind="front" empty={<Hero><Begin /></Hero>} load={desk => desk.call<Portal>("portal")}>{(desk, found) => {
    const open = new Set(desk.menu.flatMap(g => g.pages.map(p => p.id)));
    return <>
      <Hero>{found.flows?.rule ? <Same desk={desk} flows={found.flows} rule={found.flows.rule} /> : null}</Hero>
      {!!found.waiting.length && <Waiting desk={desk} all={found.waiting} />}
      <section>
        <h2>Two products, for two kinds of work</h2>
        <div className="products">
          {PRODUCTS.map(p => <article key={p.id}>
            <h3><Mark of={p.id} />{p.name}</h3>
            <dl>{ROWS.map(([name, says]) => <div key={name}><dt>{name}</dt><dd>{says[p.id]}</dd></div>)}
              <div><dt>Now, in {desk.companyName}</dt><dd>{p.id === "assistant" ? `${many(found.counts.article, "article")} and ${many(found.counts.action, "action")}.` : found.flows?.here ? `${and(found.flows.names)}. ${found.counts.open ? many(found.counts.open, "open case") : "No open cases"}.` : "No flows yet."}</dd></div></dl>
            <p className="row">
              {p.id === "assistant" ? <><Link className="button main" href={desk.address("/assistant")} prefetch={false}>Open OntAll Assistant</Link><Link className="button" href={desk.address("/bench")} prefetch={false}>Talk to it</Link></>
                : found.flows && !found.flows.here ? <Link className="button main" href={`/flows?company=${found.flows.company}`} prefetch={false}>See the flows of {found.flows.name}</Link>
                  : <><Link className="button main" href={desk.address("/flows")} prefetch={false}>Open OntAll Flows</Link><Link className="button" href={desk.address("/processes")} prefetch={false}>See the processes</Link></>}
            </p>
          </article>)}
        </div>
      </section>
      <section className="both">
        <div><h2>What they share</h2><p>It is written once. Neither product has rules of its own hidden in a prompt.</p></div>
        <ul>{SHARED.map(([name, says, now, page]) => <li key={name}><h3>{name}</h3><p>{says}</p><p className="now">{now(found.counts)}</p>{page && open.has(page[0]) && <Link href={desk.address(`/${page[0]}`)} prefetch={false}>{page[1]}</Link>}</li>)}</ul>
      </section>
    </>;
  }}</Screen>;
}

const Hero = ({ children }: { children: ReactNode }) => <section className="hero">
  <div className="pitch">
    <h1>Write down how your company works. Two products follow it</h1>
    <p>Your concepts, your rules and who may do what are written once. OntAll Assistant answers customers with them. OntAll Flows carries the processes of operations with them. In both, the model reads and proposes, code decides, and people approve.</p>
  </div>
  {children}
</section>;

/** One rule, as each country has it, and where each product follows it */
function Same({ desk, flows, rule }: { desk: Desk; flows: { name: string; here: boolean }; rule: Rule }) {
  const { say } = useFrame(), [now, setNow] = useState(rule.countries[0]);
  return <div className="sheet">
    <h2>One rule, followed in both</h2>
    <div className="stack">
      {rule.countries.length > 1 && <Choices label="Country" all={rule.countries.map(c => [c, c.name])} now={now} pick={c => { setNow(c); say(`${c.name}: ${c.says}`); }} />}
      <p className="answer one-rule">{now.says}</p>
    </div>
    <ul className="followed">
      <li><Mark of="assistant" /><p><b>{nameOf("assistant")}</b> checks it when a customer asks in the chat: “{rule.assistant}”.</p></li>
      <li><Mark of="flows" /><p><b>{nameOf("flows")}</b> checks it before the step “{rule.step}”, in “{rule.flow}”.</p></li>
    </ul>
    <p className="note small">{flows.here ? "Change it once and both follow the new one." : `An example of ${flows.name}: ${desk.companyName} has no flows yet.`}</p>
  </div>;
}

const Waiting = ({ desk, all }: { desk: Desk; all: Portal["waiting"] }) => <section className="yours-now">
  <h2>What waits for you</h2>
  <ul>{all.map(w => <li key={w.page}><Link href={desk.address(`/${w.page}`)} prefetch={false}><Mark of={w.product} /><b>{w.n}</b><span>{w.name}<small>{nameOf(w.product)}</small></span></Link></li>)}</ul>
</section>;
