// What every page of the staff gets: who has signed in, in which company, and how to call the server and to go to another page.
export type Page = { id: string; name: string };
export type Group = { name: string; pages: Page[] };
/** `only_reads`: they have no permission, so they see what is published and nothing of how it is made */
export type Me = { id: string; name: string; role: string; only_reads: boolean; /** Whoever gives access, by name. null: nobody else does */ ask: string | null; menu: Group[] };
export type More = Record<string, string | number | null | undefined>;
export type Model = { provider: string; model: string; ready: boolean; key: string };
export type Call = <T = any>(name: string, body?: object) => Promise<T>;      // what Python answers has no types yet

export type Desk = {
  company: string; companyName: string; me: Me; menu: Group[];
  /** POST /api/desk/<name> */ call: Call;
  /** POST /api/<name> */ api: Call;
  info: () => Promise<{ model: Model } & Record<string, any>>;
  /** An address of the web, with the company. `more`: what else the page needs to open the same again */ address: (path: string, more?: More) => string;
  /** Opens another page, or this one again. It ends when it is shown */ visit: (path: string, more?: More, hash?: string) => Promise<void>;
  /** Changes the address without opening anything */ move: (path: string, more?: More) => void;
  begin: () => Promise<void>; say: (text: string) => void;
  /** false once another page has been opened */ alive: () => boolean;
};

/** What this web is called for whoever uses it: `portal`, as one of its products */
export const webName = (portal: boolean) => portal ? "Company knowledge" : "OntAll";

export class Refused extends Error {      // the server said no, and why
  /** `missing`: what an address names, if there is no such piece */ constructor(text: string, readonly status?: number, readonly field?: string, readonly now?: unknown, readonly missing?: string) { super(text); }
}

/** An address names something that there is not. It is said so, and never that a permission is missing */
export const absent = (what: string, called: string) => new Refused(`There is no such ${what}.`, 400, undefined, undefined, called);
export const nothingCalled = (name: string) => `Nothing here called ${name}`;
/** What to do without a permission: whom to ask */
export const askFor = (me: Me) => me.ask ? `Ask ${me.ask} for it.` : "Nobody else can give access yet.";
/** The number that an address names. Anything else is nothing that there is */
export function whole(what: string, said: string) { if (!/^\d{1,9}$/.test(said)) throw absent(what, said); return Number(said); }

/** The server did not say no: it did not answer at all */
export const silent = (e: unknown) => e instanceof Refused && (e.status === undefined || e.status === 502);
/** The same, as it is said when this web is one of the products of the portal */
export const SILENT = { title: "Company knowledge isn't responding", text: "We can't show anything of it right now. You can still go to Work and Team knowledge." };

const SENT = "sent-to-sign-in", TWICE = 10_000;
/** The working day is over, or they have signed out in another page: they sign in, and come back to this one. false if they have just done it, and it would go on for ever */
function toSignIn() {
  if (Date.now() - Number(sessionStorage.getItem(SENT)) < TWICE) return false;
  sessionStorage.setItem(SENT, String(Date.now()));
  location.assign(`/sign-in/start?${new URLSearchParams({ to: location.pathname + location.search + location.hash, quietly: "1" })}`);
  return true;
}

/** `within`: milliseconds after which it counts as no answer. Without it, it waits: some calls ask a model */
export async function post(path: string, body: object, within?: number) {
  let r: Response;
  try {
    r = await fetch(`/api/${path}`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body), signal: within ? AbortSignal.timeout(within) : undefined });
  } catch { throw new Refused("The web does not answer. Is it still running?"); }
  const data = await r.json().catch(() => ({ error: "The server gave an answer that this page does not understand." }));
  if (r.status === 401) { if (toSignIn()) return new Promise<never>(() => {}); throw new Refused("You have signed in, but the server does not accept it. Whoever runs it has to see that it uses the same sign-on as the web.", 401); }
  if (!r.ok) throw new Refused(data.error, r.status, data.field, data.now, data.missing);
  return data;
}

export function addressOf(company: string | undefined, path: string, more: More = {}) {
  const all = new URLSearchParams(Object.entries(more).filter(([, v]) => v).map(([k, v]) => [k, String(v)]));
  if (company) all.set("company", company);
  return all.size ? `${path}?${all}` : path;
}

export const stored = (key: string) => { try { return localStorage.getItem(key); } catch { return null; } };      // a browser may forbid it: then nothing is remembered
export const store = (key: string, value: string | null) => { try { if (value) localStorage.setItem(key, value); else localStorage.removeItem(key); } catch { /* not remembered */ } };
