"use client";
// A new article or topic, /drafts/new, with ?kind=, ?topic= and, if it goes in a draft that there is already, ?draft=.
import { useState } from "react";
import { Screen } from "@/frame/screen";
import type { Desk } from "@/lib/desk";
import { Wrong } from "@/parts/parts";
import { To } from "@/parts/to";
import { Trail } from "../shared";

type Named = { id: string; name: string };
type Tree = { made: boolean; departments: (Named & { open?: unknown })[] };

/** Every topic of a department, that the server gives in pages */
async function topicsOf(desk: Desk, department: string) {
  const all: Named[] = [];
  for (let page = 0, total = 1; all.length < total && page < 40; page++) { const got = await desk.call<{ total: number; items: Named[] }>("content_tree", { department, page }); total = got.total; all.push(...got.items); if (!got.items.length) break; }
  return all;
}

export default () => <Screen name="drafts" exact={false} load={async desk => {
  const asked: Record<string, string | undefined> = Object.fromEntries(new URLSearchParams(location.search)), start = await desk.call<Tree>("content_tree", asked.topic ? { at: { kind: "topic", id: asked.topic } } : {});
  const team = (start.departments.find(d => asked.topic && d.open) ?? start.departments[0]).id;
  return { asked, start, team, topics: await topicsOf(desk, team) };
}}>{(desk, first) => <Write desk={desk} {...first} />}</Screen>;

function Write({ desk, asked, start, team: begin, topics: first }: { desk: Desk; asked: Record<string, string | undefined>; start: Tree; team: string; topics: Named[] }) {
  const [kind, setKind] = useState(!start.made && asked.kind === "topic" ? "topic" : "article"), [team, setTeam] = useState(begin), [topics, setTopics] = useState(first), [topic, setTopic] = useState((first.find(t => t.id === asked.topic) ?? first[0])?.id ?? ""), [name, setName] = useState(""), [wrong, setWrong] = useState(""), [busy, setBusy] = useState(false);
  const article = kind === "article", failed = (e: unknown) => { setWrong((e as Error).message); desk.say((e as Error).message); };
  async function pick(id: string) { setTeam(id); try { const all = await topicsOf(desk, id); setTopics(all); setTopic(all[0]?.id ?? ""); } catch (e) { failed(e); } }
  async function begins() {
    setBusy(true); setWrong("");
    try {
      const draft = Number(asked.draft), into = draft ? { id: draft, revision: (await desk.call("draft_get", { id: draft })).draft.revision } : {};
      const made = await desk.call("draft_new", { kind, name, ...(article ? { topic } : { department: team }), ...into });
      await desk.visit(`/drafts/${made.id}`, { kind: made.kind, card: made.card });
    } catch (e) { setBusy(false); failed(e); }
  }
  const options = (all: Named[]) => all.map(x => <option key={x.id} value={x.id}>{x.name}</option>);
  return <>
    <div><Trail>{asked.draft && <To href={`/drafts/${asked.draft}`}>This draft</To>}</Trail><div className="head"><div><h1>Write a new one</h1><p className="note">It goes to a draft. Customers do not see it.</p></div></div></div>
    <form className="stack boxed narrow" onSubmit={e => { e.preventDefault(); begins(); }}>
      <label className="field">What to write<select value={kind} onChange={e => setKind(e.target.value)}>{options(start.made ? [{ id: "article", name: "An article" }] : [{ id: "article", name: "An article: a question and its answer" }, { id: "topic", name: "A topic: a group of articles" }])}</select></label>
      <label className="field">Department<select value={team} onChange={e => pick(e.target.value)}>{options(start.departments)}</select></label>
      <label className="field" hidden={!article}>Topic<select value={topic} onChange={e => setTopic(e.target.value)}>{options(topics)}</select></label>
      <label className="field">{article ? "Question that it answers" : "Name of the topic"}<input maxLength={300} required value={name} onChange={e => setName(e.target.value)} />
        <small>{article ? "As a customer would ask it. Its address comes from these words and does not change afterwards." : "Its address comes from these words and does not change afterwards."}</small></label>
      <Wrong>{wrong}</Wrong><div className="row"><button className="main" disabled={busy}>Start writing</button></div></form>
  </>;
}
