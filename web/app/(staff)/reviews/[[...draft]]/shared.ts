// What the review of a proposal gets from the server.
import type { Asked, Side } from "@/parts/checked";
import type { About } from "@/parts/dates";
import type { Disagreed } from "@/parts/disagree";
import type { Level, Source } from "@/parts/parts";
import type { Earlier, Reason, Signer, Together } from "@/parts/signing";
import type { Stop } from "@/parts/stopping";
import type { Tried } from "@/parts/invented";
import type { Case, Kind, Replay } from "@/parts/told";

export type Line = { parts: string[]; changed: boolean };
export type Piece = {
  kind: string; id: string; name: string; department: string; state: "new" | "removed" | "changed"; asked: string[]; changes: { field: string; name: string; before: Line[]; after: Line[] }[];
  proof: { field: string; name: string; sentences: { n: number; text: string; new: boolean; proof: "sentence" | "piece" | "none"; sources: Source[] }[] }[];
  countries: { id: string; name: string; state: string; own?: { figures: string[]; text: string; who: string[] } }[] };
type Reply = { text?: string; error?: string };
export type Answer = { asked: string; country: string; language: string; verdict?: string; note?: string; before?: Reply; after?: Reply };
type Turned = { right: number; n: number };
export type Test = { state: string; says: string; losses: number; accepted_loss?: string; accepted_by?: string; model: string; at: string; against: string; said: { n: number; better: number; worse: number; answers: Answer[]; phrases: { text: string; country: string; language: string; before: Turned; after: Turned }[] } };
export type Check = { figures: Record<"questions" | "better" | "same" | "unclear" | "worse", number>; rows: (Asked & { before: Side; after: Side; reason?: { by: string; text: string } })[]; model: string; at: string; repeat: number; against: string; experiments: (number | null)[] };
export type Rules = { says: string; way: string; phases?: string; waits: boolean; sample: number[]; replay?: Replay; rules: { kind: Kind; id: string; name: string; heading?: string; before?: string; after?: string; countries: { name: string; says: string; after?: string }[] }[] };
export type Dates = About & { stops: boolean; pieces: { kind: string; card: string; title: string; topic?: string; level: string; places: { market: string; name?: string; now?: string; proposed?: string; needed: boolean }[] }[] };
export type Proof = { kind: string; card: string; field: string; where: string; text: string; sources: Source[] };
export type Version = { kind: string; id: string; name?: string; version: number };
export type Review = {
  draft: { title: string; state: keyof typeof STATE; revision: number; authors: string[]; origin?: string; on?: string; together?: Together }; request: { by: string; at: string; reason: string; says?: string; stuck?: string }; pieces: Piece[]; risk: Level; why: Reason[]; raise: string[];
  can: boolean; look: boolean; author: boolean; edit: boolean; unreviewed: boolean; stops: Stop[]; again: Earlier[]; steps: { says: string; by: string; unsure: number; lost: { text: string; where: string }[] }[]; broken: { a: { name: string }; b: { id: string; name: string }; says: string; by: string }[];
  customers?: Tried; rules?: Rules; disagreed?: Disagreed; test: Test; check?: Check; review?: Dates; question?: Proof; if_edited: string[]; signers: Signer[]; will_tell: { name: string; of: string }[]; told: string[]; versions: Version[];
  decided: { decision: keyof typeof ENDED; by: string; at: string; reason?: string; evidence?: { text: string; answer?: { where: string } } }[]; release?: number };

export const ENDED = { approve: "Approved", send_back: "Sent back", reject: "Rejected" };
export const STATE = { in_review: ["Waiting for a signature", "tag wait"], scheduled: ["Signed, not published yet", "tag good"], published: ["Published", "tag good"], returned: ["Sent back", "tag bad"], rejected: ["Rejected", "tag bad"], discarded: ["Discarded", "tag"], open: ["Being written", "tag"] };
export const words = (line: Line) => line.parts.join("");
/** What a sentence of a proposal is known by, to say which ones are new since somebody opened it */
export const mark = (p: Piece, field: string, line: Line) => `${p.id} ${field} ${words(line)}`;
