// A conversation of the test bench: what is said in it and what happens inside. It is kept while the web is not reloaded, so it goes on and is still there when whoever tests comes back.
import type { Desk } from "@/lib/desk";
import type { Card } from "@/parts/change";
import type { Event } from "@/parts/trace";

export type Question = { kind: "confirm" | "verify" | "country"; action: string; target: string; parameters: Record<string, unknown>; text?: string; card?: Card };
export type Ended = { state: string; text: string; at?: string; card?: Card };
export type Request = { id: number; number?: string; sent: boolean; languages?: string[]; names: Record<string, string> };
/** `answer`: what was chosen, once it is */
export type Item = { id: number } & ({ kind: "said"; cls: string; text: string; approved?: boolean } | { kind: "ended"; ended: Ended } | { kind: "question"; question: Question; answer?: string } | { kind: "request"; request: Request; answer?: string } | { kind: "stopped"; says: string; piece: { kind: string; id: string } });
type New<T = Item> = T extends Item ? Omit<T, "id"> : never;
type Reply = { first: string[]; results: Ended[]; stopped?: { says: string; kind: string; id: string }; reply?: string; notices: string[]; question?: Question; requests?: Request[]; trace: Event[]; verification: string; checking: boolean };
type News = { checking: boolean; news: (Ended & { id: number; notices: string[] })[] };
/** What happened inside: the title of each turn, and what came of it */
export type Inside = { turn: string } | { events: Event[] };
type Now = { items: Item[]; inside: Inside[]; identity: string; busy: boolean; text: string; system: string; answers: number };

const kept = new Map<string, Talk>();
export const forget = (company: string) => { for (const key of [...kept.keys()]) if (key.startsWith(`${company}/`)) kept.delete(key); };
export const busy = (company: string) => [...kept].some(([key, t]) => key.startsWith(`${company}/`) && t.now.busy);
export const again = (company: string, customer: string) => { kept.delete(`${company}/${customer}`); };
export function talk(desk: Desk, customer: string) {
  const key = `${desk.company}/${customer}`;
  if (!kept.has(key)) kept.set(key, new Talk(key, customer, desk));
  return kept.get(key)!;
}

export class Talk {
  /** `answers`: how many times something may have changed what the chat can see */
  now: Now = { items: [], inside: [], identity: "", busy: false, text: "", system: "answers", answers: 0 };
  id: number | null = null;
  private seen = new Set<() => void>();
  private watching = false;
  private last = 0;
  private count = 0;
  constructor(readonly key: string, private customer: string, private desk: Desk) {}
  listen = (look: () => void) => { this.seen.add(look); return () => { this.seen.delete(look); }; };
  set(more: Partial<Now>) { this.now = { ...this.now, ...more }; this.seen.forEach(look => look()); }

  private add(...all: New[]) { const items = all.map(x => ({ ...x, id: ++this.count }) as Item); this.set({ items: [...this.now.items, ...items] }); return items[0]?.id; }
  private approved(texts: string[]) { this.add(...texts.map(text => ({ kind: "said" as const, cls: "fixed", text, approved: true }))); }
  private inside(...all: Inside[]) { this.set({ inside: [...this.now.inside, ...all] }); }
  private answer(id: number, answer: string) { this.set({ items: this.now.items.map(x => x.id === id ? { ...x, answer } as Item : x) }); }

  say(words: string) {
    const text = words.trim(); if (!text || this.now.busy) return;
    this.set({ text: "", items: this.now.items.map(x => x.kind === "question" && x.answer === undefined ? { ...x, answer: "" } : x) });      // what was waiting is no longer confirmed
    this.add({ kind: "said", cls: "me", text }); this.inside({ turn: `“${text.length > 60 ? `${text.slice(0, 60)}…` : text}”` }); this.go("message", { text });
  }
  choose(item: number, title: string, body: object) { this.answer(item, title); this.inside({ turn: title }); this.go("answer", body); }

  private async go(name: string, body: object) {
    this.set({ busy: true });
    const { api, say } = this.desk;
    try {
      this.id ??= (await api<{ id: number }>("start", { customer: this.customer })).id;
      const r = await api<Reply>(name, { id: this.id, ...body });
      this.approved(r.first); this.add(...r.results.map(ended => ({ kind: "ended" as const, ended })));
      if (r.stopped) this.add({ kind: "stopped", says: r.stopped.says, piece: r.stopped });
      if (r.reply) this.add({ kind: "said", cls: "", text: r.reply });
      this.approved(r.notices); if (r.question) this.add({ kind: "question", question: r.question });
      this.add(...(r.requests ?? []).map(request => ({ kind: "request" as const, request })));
      this.inside({ events: r.trace }); this.set({ identity: `Identity check: ${r.verification}` }); if (r.checking) this.watch();
    } catch (e) { this.add({ kind: "said", cls: "error", text: (e as Error).message }); say((e as Error).message); }
    this.set({ busy: false, answers: this.now.answers + 1 });
  }
  /** The customer sends it, not the assistant */
  async send(item: number, request: Request, language: string | null) {
    const done = await this.desk.api<{ number?: string }>("chat/send", { id: this.id, request: request.id, answers: language });
    this.answer(item, request.sent ? "Noted" : done.number ? `Sent. Number ${done.number}` : "Somebody already has it"); this.inside({ turn: "The customer sent the request" }); this.set({ answers: this.now.answers + 1 });
  }
  /** While a change is not confirmed: the server looks again by itself, and here it is asked how it went */
  private async watch() {
    if (this.watching) return;
    this.watching = true;
    for (let on = true, misses = 0; on && misses < 200 && kept.get(this.key) === this;) {
      await new Promise(done => setTimeout(done, 3000));
      try {
        const r = await this.desk.api<News>("news", { id: this.id, after: this.last });
        on = r.checking; misses = 0;
        for (const { notices, ...n } of r.news) { this.last = n.id; this.add({ kind: "ended", ended: n }); this.approved(notices); this.inside({ turn: "Later, without anybody writing" }, { events: [{ kind: "news", state: n.state }] }); }
        if (r.news.length) this.set({ answers: this.now.answers + 1 });
      } catch { misses++; }
    }
    this.watching = false;
  }
}
