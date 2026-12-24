// What the editor of a rule gets from the server. A condition is what is compared, how, and with what.
import type { Engine } from "@/parts/parts";
import type { Kind, Replay } from "@/parts/told";

export type Value = string | number | boolean | null | (string | number)[];
export type Condition = [string, string, Value];
export type Datum = { name: string; type: "number" | "yesno" | "text"; how: string[]; choices?: { id: string; name: string }[]; unseen?: boolean };
export type Piece = { kind: Kind; card: string; market?: string; draft?: number };
export type Typed = Record<string, any>;      // each field has a type of its own, and the server checks it
export type Rule = {
  name: string; heading: string; changed: boolean; department: string; country?: string; market?: string; version: number; can: boolean; author: boolean; says?: string; way?: string; phases?: string; reports: number; sample: number; cost?: number; engine: Engine; spoken: string[];
  fields: Record<string, { now?: any; before?: any }>; words: { now: string; before: string }; data: Record<string, Datum>; levels: { id: string; name: string; says: string }[]; policies: { id: string; rule: string }[]; markets: { id: string; name: string; own: boolean }[];
  used: { id: string; name: string }[]; where: { name: string; says: string }[]; others: { id: number; by?: string; state: string }[]; not_touched: { markets: { name: string }[] }[]; undefined: { text: string }[]; notes: { ok: boolean; text: string }[];
  sounds: { id: number; language: string; text: string; by?: string; lost: string[]; reviews: boolean }[]; draft?: { id: number; revision: number; state: string; changed: boolean; pieces: number }; replay?: Replay };
