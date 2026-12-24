// The conversation of a customer: what is said in it, and what each button asks of the server. Nothing is decided here: the server says what there is to show, and only what a customer may read.
import type { Card } from "@/parts/change";
import { type Blanks, type By, type Complaint, type Hours, type Names, type Page, type Speech, speech } from "./speech";

export type Question = { kind: "confirm" | "verify" | "country"; text: string; card?: Card };
export type Ended = { state: string; text: string; at?: string; card?: Card };
export type Piece = { name: string; text: string; terms: Record<string, unknown>; reviewed?: string; links: string[] };
export type Team = { names: Names; hours: string };
export type Request = { id: number; names: Names; sent: boolean; number?: string; languages?: string[] | null; language: string; when: Hours; by?: By; about: { thing?: string; wants: string; explained?: string } };
export type Writing = { text: string; language: string; languages?: string[] | null; due?: string; next?: string; until?: string };
type Told = { id: number; text: string; language: string; original?: string; written_in?: string };
type Press = { name?: string; label?: Names; main?: boolean; run: () => void };
/** `answer`: what was chosen, or null if something else was written instead */
export type Item = { id: number } & (
  { kind: "text"; cls: string; who: Who; text: string; lang?: string } | { kind: "fixed"; name: string; blanks?: (say: Speech) => Blanks } | { kind: "ended"; ended: Ended; lang: string } | { kind: "question"; question: Question; lang: string; answer?: string | null }
  | { kind: "prepared"; prepared: number; names: Names; question: Question; lang: string; answer?: string | null } | { kind: "colleague"; names: Names; message: Told } | { kind: "under"; reply: Reply } | { kind: "options"; teams?: boolean; all: Press[] }
  | { kind: "contact"; call: string; body: object } | { kind: "request"; request: Request; team?: Team; /** the customer has not sent it yet */ waits: boolean } | { kind: "complaining"; writing: Writing } | { kind: "receipt"; receipt: Complaint } | { kind: "complaint"; number: string } | { kind: "simulated" });
type New<T = Item> = T extends Item ? Omit<T, "id"> : never;
type Who = "assistant" | "you" | "person";
export type Reply = { message: number; language: string; first: string[]; results: Ended[]; checking: boolean; attended: boolean; requests: Request[]; options: boolean; reply?: string; notices: string[]; question?: Question; sources: Piece[]; looked: string[]; as?: "visitor" | "representative"; market?: string; contact?: boolean; said?: string };
type Person = { teams?: { id: string; names: Names }[]; unsure?: boolean; already?: boolean; team: Team; texts: string[]; request?: Request; contact?: boolean };
type Later = { id: number; names: Names; language: string; message?: Told; prepared?: number; question?: Question; result?: Ended; notices: string[] } & Ended;
type News = { checking: boolean; attended: boolean; complaints: Complaint[]; news: Later[] };

export type Now = {
  page: Page | null; /** what the page says instead of opening */ missing: string; /** that there is somebody to talk as */ open: boolean; language: string; market: string | null; /** the language that the customer chose. null: the one they write in */ fixed: string | null;
  items: Item[]; busy: boolean; text: string; /** the last reply, which can be said in easier words */ latest: number | null; choosing: "language" | "country" | null; complaints: Record<string, Complaint>; /** for whoever listens to the page */ told: { text: string; lang?: string } };

/** Where something that was said is on the page */
const at = (id: number) => document.querySelector<HTMLElement>(`[data-item="${id}"]`);

export class Talk {
  now: Now = { page: null, missing: "", open: false, language: "en", market: null, fixed: null, items: [], busy: false, text: "", latest: null, choosing: null, complaints: {}, told: { text: "" } };
  customer = "";
  who: "customer" | "visitor" | "representative" = "customer";
  private seen = new Set<() => void>();
  private todo: (() => void)[] = [];
  private begun: Promise<{ id: string }> | null = null;      // two presses at once are still one conversation
  private opened = false;
  private watching = false;
  private last = 0;
  private count = 0;

  listen = (look: () => void) => { this.seen.add(look); return () => { this.seen.delete(look); }; };
  set(more: Partial<Now>) { this.now = { ...this.now, ...more }; this.seen.forEach(look => look()); }
  /** Something to do once what has just changed is painted */
  after(work: () => void) { this.todo.push(work); this.set({}); }
  painted() { this.todo.splice(0).forEach(work => work()); }
  get say() { return speech(this.now.page!, this.now.language, this.now.market); }

  add(x: New) { const id = ++this.count; this.set({ items: [...this.now.items, { ...x, id } as Item] }); return id; }
  remove(...ids: number[]) { this.set({ items: this.now.items.filter(x => !ids.includes(x.id)) }); }
  change(id: number, more: object) { this.set({ items: this.now.items.map(x => x.id === id ? { ...x, ...more } as Item : x) }); }
  tell(text: string, lang: string | undefined = this.now.language) { this.set({ told: { text, lang } }); }
  /** A text of the company, in the language in which it was said */
  written(text: string, lang: string, cls = "fixed") { return this.add({ kind: "text", cls, who: "assistant", text, lang }); }
  /** A text of the page itself, which changes with its language */
  fixed(name: string, blanks?: (say: Speech) => Blanks) { this.add({ kind: "fixed", name, blanks }); this.tell(this.say.t(name, blanks?.(this.say))); }
  /** Whoever was on a button that is gone goes back to where they write */
  back() { this.after(() => { if (document.activeElement === document.body || !document.activeElement) this.write(); }); }
  /** To the last thing that has been said. On a very short screen it is the page that moves */
  down() { const box = document.getElementById("said")!; box.scrollTop = box.scrollHeight; scrollTo(0, document.body.scrollHeight); }
  write() { document.getElementById("text")?.focus({ preventScroll: true }); }
  private options(all: Press[], teams = true) { const id = this.add({ kind: "options", teams, all }); if (teams) this.after(() => at(id)?.querySelector("button")?.focus({ preventScroll: true })); return id; }
  /** What was waiting is no longer: something else has been written */
  private clear() { this.set({ items: this.now.items.filter(x => x.kind !== "options").map(x => x.kind === "question" && x.answer === undefined ? { ...x, answer: null } : x) }); }
  private clearTeams() { this.set({ items: this.now.items.filter(x => x.kind !== "options" || !x.teams) }); }

  private async post<T>(name: string, body: object): Promise<T> {
    const r = await fetch(`/api/chat/${name}`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
    if (!r.ok) throw new Error(String(r.status));
    return r.json();
  }
  async call<T = unknown>(name: string, body: object = {}): Promise<T> {
    const { page, language, fixed } = this.now, { company, as } = page!;
    this.begun ??= this.post("start", as ? { company, as, speaks: language, language: fixed } : { company, customer: this.customer, language: fixed });
    let id: string;
    try { id = (await this.begun).id; } catch (e) { this.begun = null; throw e; }
    return this.post<T>(name, { id, language: this.now.fixed, ...body });
  }

  async begin() {
    if (this.opened) return; this.opened = true;
    const query = new URLSearchParams(location.search); let page: Page;
    try { this.customer = decodeURIComponent(location.pathname.split("/")[2] || ""); } catch { /* there is no such customer */ }
    try { page = await this.post<Page>("open", { company: query.get("company"), customer: this.customer, as: this.customer ? null : query.get("as") }); } catch { return this.set({ missing: "The page did not open. Is server.py running?" }); }
    if (page.missing) return this.set({ missing: page.missing });
    if (!page.customer && !page.as) return this.set({ page });
    this.who = page.as ?? "customer";
    this.set({ page, open: true, language: page.as ? navigator.languages.map(x => x.slice(0, 2).toLowerCase()).find(x => page.texts.hello[x]) ?? page.main : page.main });
    this.add({ kind: "simulated" }); this.fixed("hello");
    this.status(page.complaints ?? [], true);
    if (page.as === "representative") { this.fixed("on_behalf"); this.options([{ name: "ask_person", run: () => { this.clear(); this.person({}); } }], false); }
  }

  // ---- What the customer writes, and the answers
  speak(to: string) { if (this.now.page!.texts.hello[to]) this.set({ language: to }); }      // what has already been said stays as it was
  send() {
    const text = this.now.text.trim(); if (!text || this.now.busy) return;
    this.clear(); const mine = this.add({ kind: "text", cls: "me", who: "you", text }); this.set({ text: "" }); this.go("message", { text }, { id: mine, text });
  }
  answer(id: number, body: object, chosen: string) { this.change(id, { answer: chosen }); this.go("answer", body); }
  simpler() { this.go("simpler", {}); }
  country(market: string, asked?: number) { if (asked) this.change(asked, { answer: this.say.own(this.now.page!.markets![market]) }); else this.clear(); this.go("country", { market }); }

  private async go(name: string, body: object, mine?: { id: number; text: string }) {
    this.set({ busy: true, latest: null }); this.tell(this.say.t("writing"));
    const wait = this.add({ kind: "text", cls: "", who: "assistant", text: "…" });
    let r: Reply | undefined;
    try { r = await this.call<Reply>(name, body); } catch { if (mine && !this.now.text) this.set({ text: mine.text }); }      // what they wrote is not lost
    this.remove(wait); this.set({ busy: false });
    if (!r) { this.fixed("failed"); if (name === "answer") this.watch(); return this.back(); }      // what they confirmed may be on its way
    if (r.first.length) this.set({ choosing: null });      // nothing covers an emergency
    if (!this.now.fixed) this.speak(r.language);
    if (r.as) { this.who = r.as; this.set({ market: r.market ?? null }); }
    if (r.said !== undefined && mine) { this.change(mine.id, { text: r.said }); this.fixed("hidden"); }
    const { language: lang, question, reply } = r, place = [...r.first.map(x => this.written(x, lang)), ...r.results.map(ended => this.add({ kind: "ended", ended, lang })), ...(reply ? [this.written(reply, lang, "")] : [])][0];
    if (reply) { const id = this.add({ kind: "under", reply: r }); if (!question) this.set({ latest: id }); }
    r.notices.forEach(x => this.written(x, lang));
    if (question) this.add({ kind: "question", question, lang });
    r.requests.forEach(x => this.request(x));
    if (r.contact) this.contact("contact");
    if (r.checking || r.attended) this.watch();
    this.tell([...r.first, ...r.results.map(x => x.text), reply, ...r.notices, question?.text, question?.card?.warning, r.requests.length ? this.say.t("send_request") : ""].filter(Boolean).join(" "), lang);
    this.back();
    if (place) this.after(() => {      // a long reply is read from its beginning
      const it = at(place); if (it && it.getBoundingClientRect().top < document.getElementById("top")!.getBoundingClientRect().bottom) it.scrollIntoView();
    });
  }

  /** While something is not confirmed or a person has the case, the page asks how it goes */
  async watch() {
    if (this.watching) return; this.watching = true;
    for (let on = true, misses = 0, wait = 3000; on && misses < 200;) {
      await new Promise(go => setTimeout(go, wait));
      try {
        const r = await this.call<News>("news", { after: this.last });
        on = r.checking || r.attended; misses = 0; this.status(r.complaints); wait = r.checking ? 3000 : 5000;
        for (const n of r.news) {
          this.last = n.id;
          const { names, language: lang } = n;
          if (n.message) { this.add({ kind: "colleague", names, message: n.message }); this.tell(`${this.say.t("from_person", { department: this.say.own(names) })}: ${n.message.text}`, n.message.language); }
          else if (n.question) this.prepared(n.prepared!, names, n.question, lang);
          else if (n.result) { this.add({ kind: "ended", ended: n.result, lang }); this.tell(n.result.text, lang); }
          else { this.add({ kind: "ended", ended: n, lang }); n.notices.forEach(x => this.written(x, lang)); this.tell([n.text, ...n.notices].join(" "), lang); }
        }
      } catch { misses++; }
    }
    this.watching = false;
  }
  /** What the person who has the case prepares. It waits apart from what the assistant asks, so writing something else does not answer it */
  private prepared(prepared: number, names: Names, question: Question, lang: string) {
    this.add({ kind: "prepared", prepared, names, question, lang });
    this.tell([this.say.t("prepared", { department: this.say.own(names) }), question.text, question.card?.warning].filter(Boolean).join(" "), lang);
  }
  async confirm({ id, prepared, names, question }: Extract<Item, { kind: "prepared" }>, body: object, chosen: string) {
    const r = await this.call<{ results: Ended[]; question?: Question; language: string; checking: boolean }>("prepared", { prepared, kind: question.kind, ...body }), { language: lang } = r;
    this.change(id, { answer: chosen }); r.results.forEach(ended => this.add({ kind: "ended", ended, lang })); if (r.question) this.prepared(prepared, names, r.question, lang);
    this.tell([...r.results.map(x => x.text), r.question?.text].filter(Boolean).join(" "), lang); if (r.checking) this.watch(); this.back();
  }

  // ---- A person. It does not wait for the assistant, nor needs it
  async person(body: object) {
    this.clearTeams(); let r: Person;
    try { r = await this.call<Person>("person", body); } catch { this.fixed("failed"); return this.back(); }
    if (r.teams) { this.fixed("which_team"); return void this.options([...r.teams.map(x => ({ label: x.names, run: () => { this.person({ team: x.id }); } })), ...(r.unsure ? [{ name: "not_sure", run: () => { this.person({ unsure: true }); } }] : [])]); }
    this.handed(r); if (r.contact) this.contact("contact"); else this.back();
  }
  /** Who has the case, and when there are people */
  private handed(r: Person) {
    const { team } = r, { language } = this.now; if (r.already) return this.fixed("already", say => ({ department: say.own(team.names) }));
    r.texts.forEach(x => this.written(x, language)); const id = r.request && this.request(r.request, team);
    if (!r.request || r.request.sent) this.watch();
    if (r.texts.length || !id) this.tell(r.texts.join(" ")); else this.after(() => this.tell(at(id)!.querySelector<HTMLElement>(".change, p")!.innerText));      // whoever listens to the page hears the whole card
  }
  private request(request: Request, team?: Team) {
    const had = this.now.items.find(x => x.kind === "request" && x.request.id === request.id && x.waits); if (had) this.remove(had.id);
    return this.add({ kind: "request", request, team, waits: !request.sent });
  }
  /** Where to call somebody who is not identified. It is only for the case, and there is only one form at a time */
  contact(call: string, body: object = {}) { this.remove(...this.now.items.filter(x => x.kind === "contact").map(x => x.id)); this.add({ kind: "contact", call, body }); }
  contacted(id: number, r: Partial<Person> & { call?: Names }) {
    this.remove(id);
    if (r.call) { const text = this.say.own(r.call); this.written(text, this.now.language); this.tell(text); } else { if (r.team) this.handed(r as Person); this.fixed("contact_saved"); }
    this.after(() => this.write());
  }

  /** Theft or fraud. With nobody identified: what is happening, what to do now, and where to call */
  theft() {
    const own = this.now.page!.urgent!; this.clearTeams();
    if (this.who === "customer") { this.fixed("theft_ask", say => ({ department: say.own(own.names) })); return void this.options([{ name: "yes_now", main: true, run: () => { this.person({ urgent: true }); } }, { name: "not_now", run: () => { this.clearTeams(); this.back(); } }]); }
    const tell = (texts: Names) => { const text = this.say.own(texts); this.written(text, this.now.language); this.tell(text); }, chosen = (text: string) => { this.clearTeams(); this.add({ kind: "text", cls: "me", who: "you", text }); };
    const what = (now: boolean) => {
      if (now) tell(own.happening); this.fixed("what_happened");
      this.options(own.options.map(o => ({ label: o.label, run: () => { chosen(this.say.own(o.label)); tell(o.advice); this.contact("urgent", { now, what: o.id, browser: browser() }); } })));
    };
    this.fixed("happening_now");
    this.options([{ name: "yes_now", main: true, run: () => { chosen(this.say.t("yes_now")); what(true); } }, { name: "no", run: () => { chosen(this.say.t("no")); what(false); } }]);
  }

  // ---- Complaints
  /** Only one is written at a time */
  async complain() {
    const open = this.now.items.find(x => x.kind === "complaining");
    if (open) { const box = at(open.id)!; box.scrollIntoView({ block: "nearest" }); return box.querySelector("textarea")!.focus({ preventScroll: true }); }
    let writing: Writing; try { writing = await this.call<Writing>("complaint"); } catch { this.add({ kind: "fixed", name: "failed" }); return this.back(); }
    this.add({ kind: "complaining", writing });
  }
  /** It is sent: from now on it is one of those that there are, and its number is read first */
  complained(id: number, r: Complaint) {
    this.set({ complaints: { ...this.now.complaints, [r.number]: { ...r, state: "received" } } }); this.change(id, { kind: "receipt", receipt: r });
    this.after(() => at(id)?.querySelector<HTMLElement>("[tabindex]")?.focus()); this.watch();      // the team may write
  }
  /** How each complaint is, also those of another day. What changes is said to whoever listens */
  status(all: Complaint[], first = false) {
    const had = this.now.complaints; this.set({ complaints: { ...had, ...Object.fromEntries(all.map(c => [c.number, c])) } });
    for (const c of [...all].reverse()) {
      if (first) this.add({ kind: "complaint", number: c.number });
      else if (had[c.number] && had[c.number].state !== c.state) this.after(() => { const how = document.querySelector<HTMLElement>(`[data-complaint="${CSS.escape(c.number)}"]`); if (how) this.tell(`${c.number}. ${how.innerText}`); });
    }
  }
}

/** A random name for this browser, to count its warnings. It says nothing of who it is */
function browser() { try { return localStorage.getItem("browser") || (localStorage.setItem("browser", crypto.randomUUID()), localStorage.getItem("browser")); } catch { return null; } }
