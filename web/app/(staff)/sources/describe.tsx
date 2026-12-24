"use client";
// What a person says of a source: its name, its department, where it applies, whether it is internal and how much it weighs. The AI never decides it.
import { type ReactNode, useId } from "react";
import { and, many } from "@/lib/words";
import { type Weight, WEIGHTS } from "./shared";

type Department = { id: string; name: string; markets: string[]; all: boolean; owner: string[]; owner_of_all: boolean };
export type Form = { departments: Department[]; languages: Record<string, string>; markets: Record<string, string>; replaceable: { id: number; name: string }[] };
/** What the document seems to say, only as a hint */
export type Hints = { name?: string; language?: string; markets?: string[]; dates: string[]; internal?: number };
export type Dates = { valid_from: string; valid_until: string };
export type Said = Dates & { name: string; department: string; language: string; whole: boolean; markets: string[]; internal?: boolean; weight?: Weight };

/** Only the countries that this person may choose in that department stay */
function fit(form: Form, s: Said): Said {
  const d = form.departments.find(x => x.id === s.department);
  return d ? { ...s, whole: s.whole && d.all, markets: s.markets.filter(m => d.markets.includes(m)) } : s;
}
export const begin = (form: Form, was: Partial<Omit<Said, "whole">>, says?: Hints): Said => fit(form, { name: was.name ?? says?.name ?? "", department: was.department ?? "", language: was.language ?? says?.language ?? "", whole: was.markets?.length === 0, markets: was.markets ?? [], internal: was.internal, valid_from: was.valid_from || "", valid_until: was.valid_until || "" });
export const given = ({ whole, markets, weight, internal, ...s }: Said) => ({ ...s, markets: whole ? "all" : markets, ...(internal === undefined ? {} : { internal }) });
/** The department, and whether this person owns it in all the countries chosen: only then they say how much the source weighs */
export function mine(form: Form, s: Said) {
  const d = form.departments.find(x => x.id === s.department);
  return d && { d, owner: s.whole ? d.owner_of_all : s.markets.length ? s.markets.every(m => d.owner.includes(m)) : !!d.owner.length };
}

/** Some choices, one at a time, each with what it means */
export function Radios<T extends string>({ all, value, set, off }: { all: [T, string, string?][]; value?: T; set: (value: T) => void; off?: (value: T) => boolean }) {
  const name = useId();
  return <>{all.map(([v, text, note]) => <label key={v} className="check"><input type="radio" name={name} value={v} checked={v === value} disabled={off?.(v)} onChange={() => set(v)} /><span>{text}{note && <span className="note"> {note}</span>}</span></label>)}</>;
}
const Group = ({ title, children }: { title: string; children: ReactNode }) => <fieldset><legend>{title}</legend>{children}</fieldset>;

/** `signal`: it has customers' data, so there is only one choice, but the person still makes it */
export const Weigh = ({ value, set, signal }: { value?: Weight; set: (value: Weight) => void; signal: boolean }) => <Group title="How much does it weigh?">
  <Radios all={(Object.keys(WEIGHTS) as Weight[]).map(k => [k, ...WEIGHTS[k]])} value={signal && value !== "signal" ? undefined : value} set={set} off={v => signal && v !== "signal"} /><p className="note">{signal && "It has customers' data, so it can only be a signal."}</p></Group>;

export const Days = <T extends Dates>({ value, set }: { value: T; set: (value: T) => void }) => <div className="pair">
  <label className="field">Valid from, if it says so<input type="date" value={value.valid_from} onChange={e => set({ ...value, valid_from: e.target.value })} /></label>
  <label className="field">Valid until, that day included<input type="date" value={value.valid_until} onChange={e => set({ ...value, valid_until: e.target.value })} /></label></div>;
export const SaysDates = ({ dates }: { dates?: string[] }) => !!dates?.length && <p className="note">The document says: {dates.map(x => `“${x}”`).join(" ")}</p>;

/** `known`: its department and its language are already known, so there is no empty choice */
export function Describe({ form, value: s, set, says, known }: { form: Form; value: Said; set: (value: Said) => void; says?: Hints; known?: boolean }) {
  const d = form.departments.find(x => x.id === s.department), countries = Object.keys(form.markets), found = says?.markets ?? [], change = (more: Partial<Said>) => set(fit(form, { ...s, ...more })), off = (m: string) => !!d && !d.markets.includes(m);
  return <>
    <label className="field">Name<input maxLength={200} required value={s.name} onChange={e => change({ name: e.target.value })} /></label>
    <div className="pair"><label className="field">Department<select value={s.department} onChange={e => change({ department: e.target.value })}>{!known && <option value="">Choose one</option>}{form.departments.map(x => <option key={x.id} value={x.id}>{x.name}</option>)}</select></label>
      <label className="field">Language<select value={s.language} onChange={e => change({ language: e.target.value })}>{!known && <option value="">Choose one</option>}{Object.entries(form.languages).map(([id, name]) => <option key={id} value={id}>{name}</option>)}</select></label></div>
    <Group title="Where does it apply?"><div className="row">
        <label className="check"><input type="checkbox" checked={s.whole} disabled={!!d && !d.all} onChange={e => change({ whole: e.target.checked, ...(e.target.checked ? { markets: [] } : {}) })} />All countries</label>
        {countries.map(m => <label key={m} className="check"><input type="checkbox" checked={s.markets.includes(m)} disabled={off(m)} onChange={e => change(e.target.checked ? { whole: false, markets: countries.filter(x => x === m || s.markets.includes(x)) } : { markets: s.markets.filter(x => x !== m) })} />{form.markets[m]}</label>)}</div>
      {!!found.length && <div className="row"><p className="note">The document says: {and(found.map(m => form.markets[m]))}.</p><button type="button" onClick={() => change({ whole: false, markets: countries.filter(m => found.includes(m)) })}>Choose these</button></div>}</Group>
    <div className="stack"><Days value={s} set={change} /><SaysDates dates={says?.dates} /></div>
    <Group title="Does it have internal content?"><div className="row"><Radios all={[["yes", "Yes"], ["no", "No"]]} value={s.internal === undefined ? undefined : s.internal ? "yes" : "no"} set={v => change({ internal: v === "yes" })} /></div>
      <p className="note">Things that customers must not know. Only people of its department will read it.{!!says?.internal && ` The word “internal” is in ${many(says.internal, "passage")}.`}</p></Group></>;
}
