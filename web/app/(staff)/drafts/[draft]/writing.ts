// What is being written in a draft, and saving it by itself: one thing at a time, in order, a second after the last letter.
// It is not state of React, because what is typed has to be saved also when the page has just been left. `paint` says that something has changed.
import type { Desk, Refused } from "@/lib/desk";
import { type At, type Body, clock, type Data, type Piece } from "../shared";

const WAIT = 1000;
export const OWN = "by_market.";
export const same = (a: unknown, b: unknown) => JSON.stringify(a) === JSON.stringify(b);
export const keyOf = (p: { kind: string; id: string }) => `${p.kind}/${p.id}`;
const stash = {      // what could not be saved, for the next time that this page is open
  get: (k: string): Body | null => { try { return JSON.parse(sessionStorage.getItem(k) ?? "null"); } catch { return null; } },
  set: (k: string, v: Body | null) => { try { if (v) sessionStorage.setItem(k, JSON.stringify(v)); else sessionStorage.removeItem(k); } catch { /* not kept */ } },
};

/** What is on the screen of a piece. base: the last one that the server had. turn: it changes when the text comes from somewhere else. stale: the revision on which it was being written when somebody else saved the same piece */
export type Written = { piece: Piece; body: Body; base: Body; dirty: boolean; turn: number; stale?: number };
export type Clash = { of: Written; now: { by?: string; name?: string; at: string; revision: number; body?: Body; differences: { field: string; name: string; theirs: string[]; yours: string[] }[] } };
export type Refers = { refers: { kind: string; id: string; name: string }[]; more: number; questions: string[] };
export type Reply = Data & Partial<Refers> & { lost?: string[] };

export class Writing {
  bodies = new Map<string, Written>(); status = "Nothing changed"; clash: Clash | null = null; error = ""; retry = false; refers: Refers | null = null;
  /** It grows each time that the draft is another: its test and its signature are asked again */ turn = 0;
  private timer?: ReturnType<typeof setTimeout>; private chain = Promise.resolve(); private failed = false; private turns = 0; readonly at?: At;

  constructor(private desk: Desk, readonly id: number, readonly edit: boolean, page: At | undefined, public data: Data, public paint: () => void) {
    this.at = data.piece ? { kind: data.piece.kind, card: data.piece.id } : page;
    this.sync(); if (data.pieces.length) this.status = this.saved();
  }
  private saved() { return `Saved ${clock(this.data.draft.updated)}`; }
  private kept(p: Piece) { return `draft-${this.desk.company}-${this.desk.me?.id}-${this.id}-${keyOf(p)}`; }
  shown() { return [this.data.topic, this.data.piece].filter(p => !!p); }
  of(p: Piece) { return this.bodies.get(keyOf(p))!; }
  waiting() { return [...this.bodies.values()].some(b => b.dirty); }
  revision = () => this.data.draft.revision;
  /** Saves what is being typed, and says whether it could */
  ready = async () => { await this.flush(); return !this.clash && !this.failed; };

  /** What could not be saved the last time */
  recover() {
    for (const b of this.bodies.values()) { const was = stash.get(this.kept(b.piece)); if (was && !this.data.draft.says && !same(was, b.body)) { b.body = was; b.dirty = true; b.turn = ++this.turns; } }
    if (this.waiting()) { this.paint(); this.flush(); }
  }
  private sync() { for (const p of this.shown()) this.bodies.set(keyOf(p), { piece: p, body: structuredClone(p.body), base: p.body, dirty: false, turn: ++this.turns }); }
  /** What is said above the piece goes away once something else has been done */
  tell(error = "", retry = false) { this.error = error; this.retry = retry; this.refers = null; if (retry) this.status = "Not saved"; if (error) this.desk.say(error); this.paint(); }
  private refresh() { this.turn++; this.tell(); }

  /** Something has been typed in a piece */
  touched(p: Piece) {
    this.of(p).dirty = true; this.failed = false; clearTimeout(this.timer);
    if (!this.clash) { this.status = "Not saved yet"; this.timer = setTimeout(() => this.flush(), WAIT); }
    this.paint();
  }
  flush() { clearTimeout(this.timer); return this.chain = this.chain.then(() => this.saveAll()); }
  async again() { this.failed = false; await this.flush(); if (!this.failed && !this.clash) this.tell(); }
  private async saveAll() {
    for (const b of this.bodies.values()) {
      if (this.clash || !b.dirty) continue;
      this.status = "Saving…"; b.dirty = false; this.paint();
      try { await this.saveOne(b, true); } catch (e) {
        const x = e as Refused; b.dirty = true; stash.set(this.kept(b.piece), b.body);
        if (x.status === 409) { this.clash = { of: b, now: x.now as Clash["now"] }; this.status = "Not saved: choose above"; this.paint(); } else { this.failed = true; this.tell(x.message, true); }
        return;
      }
    }
    if (!this.waiting()) { this.status = this.data.pieces.length ? this.saved() : "Nothing changed"; this.paint(); }
  }
  private async saveOne(b: Written, again: boolean, first?: number): Promise<void> {
    const { kind, id: card } = b.piece, before = first ?? this.data.draft.revision;
    try { this.data = await this.desk.call<Data>("draft_put", { id: this.id, revision: b.stale ?? this.data.draft.revision, kind, card, body: b.body, page: this.at }); } catch (e) {
      const x = e as Refused, now = x.now as Clash["now"];
      if (x.status !== 409 || !again || b.stale !== undefined || !same(now.body, b.base)) throw e;
      this.data.draft.revision = now.revision;      // they changed another piece of the draft: there is nothing to choose
      return this.saveOne(b, false, before);
    }
    this.failed = false; stash.set(this.kept(b.piece), null);
    for (const p of this.shown()) {      // the other piece of the page, if somebody else changed it: it is shown, or asked about if something was being typed there
      const x = this.bodies.get(keyOf(p)); if (!x) continue;
      x.piece = p;
      if (x !== b && !same(x.base, p.body)) { if (x.dirty) { x.stale ??= before; continue; } x.body = structuredClone(p.body); x.turn = ++this.turns; }
      x.base = p.body;
    }
    this.refresh();
  }

  /** Something that is not typing and changes the draft. `done` looks at the answer first: true if it was not the draft. It says whether the draft is another */
  act = async (name: string, args: object, done?: (reply: Reply) => boolean): Promise<boolean> => {
    await this.flush();
    if (this.clash || this.failed) { this.desk.say("First settle what is above."); return false; }
    try {
      const reply = await this.desk.call<Reply>(name.includes("_") ? name : `draft_${name}`, { id: this.id, revision: this.data.draft.revision, page: this.at, ...args });
      if (done?.(reply)) return false;
      this.data = reply; this.sync(); this.status = this.saved(); this.refresh(); return true;
    } catch (e) {
      const x = e as Refused, gone = x.status === 409;
      if (gone) { this.data = await this.desk.call<Data>("draft_get", { id: this.id, edit: this.edit, page: this.at }); this.sync(); this.refresh(); }
      this.tell(gone && !name.includes("_") ? `${x.message} This is how it is now. Do it again if you still want to.` : x.message); return false;
    }
  };
  async discard() {
    clearTimeout(this.timer); await this.chain; for (const b of this.bodies.values()) { b.dirty = false; stash.set(this.kept(b.piece), null); }
    try { await this.desk.call("draft_discard", { id: this.id }); await this.desk.visit("/drafts"); } catch (e) { this.tell((e as Error).message); scrollTo(0, 0); }
  }

  // ---- Two people wrote the same piece: both texts, and one to choose for each part
  /** Whether this person had changed that part */
  mine(field: string) { const b = this.clash!.of; return !same(part(b.body, field), part(b.base, field)); }
  settle(mine: string[]) {
    const { of: b, now } = this.clash!, merged = structuredClone(now.body ?? b.body);
    for (const f of mine) take(merged, b.body, f, Object.keys(this.data.markets));
    b.body = merged; b.base = now.body ?? b.base; b.dirty = true; b.turn = ++this.turns; delete b.stale; this.data.draft.revision = now.revision; this.clash = null; this.refresh(); this.flush();
  }
}

/** A field, or what a country changes: by_market.IE is whether it exists there and its texts */
const part = (body: Body, f: string) => f.startsWith(OWN) ? [body.markets?.includes(f.slice(OWN.length)) ?? true, body.by_market?.[f.slice(OWN.length)] ?? {}] : body[f];
function take(body: Body, from: Body, f: string, all: string[]) {
  if (!f.startsWith(OWN)) { if (f in from) body[f] = structuredClone(from[f]); else delete body[f]; return; }
  const m = f.slice(OWN.length), [exists, own] = part(from, f) as [boolean, object], there = all.filter(x => x === m ? exists : body.markets?.includes(x) ?? true);
  body.markets = there; body.by_market = { ...body.by_market }; delete body.by_market[m];
  if (Object.keys(own).length) body.by_market[m] = structuredClone(own);
}
