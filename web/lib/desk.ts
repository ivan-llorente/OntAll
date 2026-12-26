// What every page of the staff gets: who asks, in which company, and how to call the server and to go to another page.
export type Page = { id: string; name: string };
/** `product`: which one it is of. None: it is of both */
export type Group = { name: string; product?: "assistant" | "flows" | null; pages: Page[] };
export type Person = { id: string; name: string; role: string; does: string };
/** Where to look for somebody: a department, or a kind of work. `across`: it is not of one department */
export type Place = { id: string; name: string; across: boolean; people: { id: string; does: string }[] };
export type Me = { name: string; role: string; menu: Group[] } & Record<string, unknown>;
export type More = Record<string, string | number | null | undefined>;
export type Model = { provider: string; model: string; ready: boolean; key: string };
export type Call = <T = any>(name: string, body?: object) => Promise<T>;      // what Python answers has no types yet

export type Desk = {
  company: string; companyName: string; me: Me | null; menu: Group[];
  /** POST /api/desk/<name>, as the person chosen */ call: Call;
  /** POST /api/<name> */ api: Call;
  info: () => Promise<{ model: Model } & Record<string, any>>;
  /** An address of the web, with the company. `more`: what else the page needs to open the same again */ address: (path: string, more?: More) => string;
  /** Opens another page, or this one again. It ends when it is shown */ visit: (path: string, more?: More, hash?: string) => Promise<void>;
  /** Changes the address without opening anything */ move: (path: string, more?: More) => void;
  begin: () => Promise<void>; say: (text: string) => void;
  /** false once another page has been opened */ alive: () => boolean;
};

export class Refused extends Error {      // the server said no, and why
  constructor(text: string, readonly status?: number, readonly field?: string, readonly now?: unknown) { super(text); }
}

export async function post(path: string, body: object, as?: string | null) {
  let r: Response;
  try {
    r = await fetch(`/api/${path}`, { method: "POST", headers: { "Content-Type": "application/json", ...(as ? { "X-Person": as } : {}) }, body: JSON.stringify(body) });
  } catch { throw new Refused("The web does not answer. Is it still running?"); }
  const data = await r.json().catch(() => ({ error: "The server gave an answer that this page does not understand." }));
  if (!r.ok) throw new Refused(data.error, r.status, data.field, data.now);
  return data;
}

export function addressOf(company: string | undefined, path: string, more: More = {}) {
  const all = new URLSearchParams(Object.entries(more).filter(([, v]) => v).map(([k, v]) => [k, String(v)]));
  if (company) all.set("company", company);
  return all.size ? `${path}?${all}` : path;
}

export const stored = (key: string) => { try { return localStorage.getItem(key); } catch { return null; } };      // a browser may forbid it: then nothing is remembered
export const store = (key: string, value: string | null) => { try { if (value) localStorage.setItem(key, value); else localStorage.removeItem(key); } catch { /* not remembered */ } };
