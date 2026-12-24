"use client";
// The words of customers, in every language: a table of the concepts. Each one is written in /words/concept/<id>.
import { Screen } from "@/frame/screen";
import { To } from "@/parts/to";
import { Listed, plain } from "./listed";
import { type Draft, Heading, type Lists, path } from "./shared";

export type Concept = { id: string; name: string; department: string; words: Record<string, string[]>; drafts: Record<string, Draft<string[]>[]> };
export type Words = Lists & { concepts: Concept[]; write: boolean };

export default () => <Screen name="words" load={desk => desk.call<Words>("words_list")}>{(desk, { concepts, languages, reviews }) => {
  const codes = Object.keys(languages), teams = [...new Set(concepts.map(c => c.department))].sort(), seen = (language: string) => language ? [language] : codes;
  return <><Heading now="" title="Words of customers" note="What customers call each thing. The assistant reads them to know what they are talking about, so write them as customers do, misspelled too." languages={languages} reviews={reviews} />
    <div className="stack"><Listed desk={desk} all={concepts} one="concept" none="This company has no concepts yet." cls="terms"
      filters={[{ key: "words", label: "Search" }, { key: "department", label: "Department", choices: [["", "All"], ...teams.map((t): [string, string] => [t, t])] }, { key: "language", label: "Language", choices: [["", "All"], ...codes.map((x): [string, string] => [x, languages[x]])] }]}
      fits={(c, by) => (!by.department || c.department === by.department) && (!by.words || plain([c.name, ...(by.language ? c.words[by.language] : Object.values(c.words).flat())].join(" ")).includes(plain(by.words.trim())))}
      heads={by => ["Concept", ...seen(by.language).map(x => languages[x])]}
      row={(c, by) => [<><To href={path("concept", c.id)}>{c.name}</To>{!!Object.keys(c.drafts).length && <span className="tag wait">In a draft</span>}</>, ...seen(by.language).map(x => <span key={x} lang={x}>{c.words[x].join(", ")}</span>)]} /></div></>;
}}</Screen>;
