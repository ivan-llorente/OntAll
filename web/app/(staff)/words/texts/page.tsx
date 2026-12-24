"use client";
// The fixed texts: what the program says word for word, with what is known of each one in every language.
import { Screen } from "@/frame/screen";
import { To } from "@/parts/to";
import { Listed, plain } from "../listed";
import { Filled, Heading, type Lists, path, SHORT, type State, STATE } from "../shared";

type Row = { id: string; name: string; group: string; seen: string; original: string; emergency: boolean; states: Record<string, State>; drafts: unknown[] };
export type Texts = Lists & { texts: Row[]; original: string };

export default () => <Screen name="words" exact={false} load={desk => desk.call<Texts>("words_texts")}>{(desk, { texts, languages, original, reviews }) => {
  const codes = Object.keys(languages).filter(x => x !== original), groups = [...new Set(texts.map(t => t.group))];
  const counted = (t: Row) => (["changed", "ai", "signed", "reviewed"] as State[]).map(s => { const n = Object.entries(t.states).filter(([x, y]) => x !== original && y === s).length, says = SHORT[s]!; return !!n && <span key={s} className={STATE[s][1]}>{n} {says[0].toLowerCase()}{says.slice(1)}</span>; });
  return <><Heading now="texts" title="Fixed texts" note={`What the program says word for word. ${languages[original]} is the original. The others are used although nobody has reviewed them.`} languages={languages} reviews={reviews} />
    <div className="stack"><Listed desk={desk} all={[...texts].sort((a, b) => Number(b.emergency) - Number(a.emergency))} one="text" none="This company has no fixed texts." cls="fixed"
      filters={[{ key: "words", label: "Search" }, { key: "group", label: "Where", choices: [["", "Everywhere"], ...groups.map((g): [string, string] => [g, g])] }, { key: "language", label: "Language", choices: [["", "All"], ...codes.map((x): [string, string] => [x, languages[x]])] }, { key: "state", label: "State", choices: [["", "Any"], ...Object.entries(SHORT)] }]}
      fits={(t, by) => (!by.group || t.group === by.group) && (!by.words || plain(`${t.name} ${t.original} ${t.seen}`).includes(plain(by.words.trim()))) && (!by.language || by.language in t.states)
        && (!by.state || (by.language ? t.states[by.language] === by.state : Object.values(t.states).includes(by.state as State)))}
      heads={by => ["Text", "The original", "Where it is seen", by.language ? languages[by.language] : "The other languages"]}
      row={(t, { language }) => [<><To href={path("text", t.id)}>{t.name}</To>{t.emergency && <span className="tag bad">Emergency</span>}{!!t.drafts.length && <span className="tag wait">In a draft</span>}</>, <Filled key="original" value={t.original} />, <span key="seen" className="note">{t.seen}</span>,
        language ? <span className={STATE[t.states[language]][1]}>{SHORT[t.states[language]]}</span> : Object.keys(t.states).length > 1 ? <div className="row">{counted(t)}</div> : <span className="note">Only for the staff</span>]} /></div></>;
}}</Screen>;
