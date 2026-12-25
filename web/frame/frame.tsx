"use client";
// The frame of every page of the staff: the header, the side and, inside, the page of the address.
// It knows the company, and who has signed in. The server checks every permission: here nothing is decided.
import Link from "next/link";
import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { createContext, Fragment, type ReactNode, useCallback, useContext, useEffect, useLayoutEffect, useMemo, useRef, useState } from "react";
import { createPortal } from "react-dom";
import { addressOf, type Group, type Me, type More, post, SILENT, silent, store, stored } from "@/lib/desk";
import { Account } from "./account";
import { Portal } from "./portal";

type Ready = { kind: "ready"; company: string };
export type State = { kind: "loading" } | { kind: "trouble"; title: string; text: string; again?: boolean } | { kind: "empty" } | Ready;
type Known = State & { asked?: string | null };
type At = { screen: string; group: string; exact: boolean; menu: Group[] };

type Frame = {
  /** This web is one of the products of the portal */ portal: boolean;
  state: State; companies: Record<string, string>;
  /** It grows each time that a page has to be opened again */ turn: number;
  address: (path: string, more?: More) => string; visit: (path: string, more?: More, hash?: string) => Promise<void>; move: (path: string, more?: More) => void;
  begin: () => Promise<void>; say: (text: string) => void; info: () => Promise<any>;
  /** Which page is open, for the menu */ arrive: (at: At, me: Me) => void;
  /** It has been painted: its title, and where to look */ shown: (title?: string) => void;
  slot: HTMLElement | null; setSide: (side: { title: string; open: boolean } | null) => void;
};
const Context = createContext<Frame | null>(null);
export const useFrame = () => useContext(Context)!;

const LOOKS = 60_000;      // milliseconds between looking at who is signed in, in a page that nobody touches
const ANSWERS = 10_000;      // milliseconds for the program in Python to say who has signed in. After that, it is told that it does not answer
const narrow = () => matchMedia("(max-width: 900px)").matches;

export function Frame({ portal, children }: { portal: boolean; children: ReactNode }) {
  const pathname = usePathname(), query = useSearchParams().toString(), here = query ? `${pathname}?${query}` : pathname, asked = new URLSearchParams(query).get("company"), router = useRouter();
  const [known, setKnown] = useState<Known>({ kind: "loading" }), [companies, setCompanies] = useState<Record<string, string>>({});
  const [turn, setTurn] = useState(0), [seen, setSeen] = useState(here), [quiet, setQuiet] = useState("");      // `quiet`: an address that has changed without opening anything
  const [at, setAt] = useState<At | null>(null), [me, setMe] = useState<Me | null>(null), [menuOpen, setMenuOpen] = useState(false), [said, setSaid] = useState("");
  const [name, setName] = useState(""), [side, setSide] = useState<{ title: string; open: boolean } | null>(null), [slot, setSlot] = useState<HTMLElement | null>(null);
  const bar = useRef<HTMLButtonElement>(null), fold = useRef<HTMLDetailsElement>(null);
  const waiting = useRef<(() => void)[]>([]), heights = useRef(new Map<string, number>()), back = useRef(0), about = useRef<Promise<any> | null>(null), order = useRef(0), first = useRef(true), leaving = useRef(false), who = useRef("");      // `leaving`: a link has been pressed. Changing the address now would stop it

  if (here !== seen) {      // while painting, so that the page of the new address already gets the new turn
    setSeen(here);
    if (here !== quiet) { setQuiet(""); setTurn(turn + 1); setMenuOpen(false); }      // coming back later to the quiet address does open it
  }
  const state: State = known.kind === "loading" || known.asked === asked || known.kind === "ready" && (!asked || known.company === asked) ? known : { kind: "loading" };      // the address is already of another company
  const company = state.kind === "ready" ? state.company : undefined;

  const load = useCallback(async () => {      // who has signed in, and the company
    const now = ++order.current, asked = new URLSearchParams(location.search).get("company"), set = (state: State) => { if (now === order.current) { setKnown({ ...state, asked }); setTurn(t => t + 1); } };
    try {
      const { companies, id, name } = await post("desk/companies", {}, ANSWERS), names = Object.keys(companies);
      if (now !== order.current) return;
      setCompanies(companies); setName(name); who.current = id;
      if (!names.length) return set({ kind: "empty" });
      if (asked && !companies[asked]) return set({ kind: "trouble", title: "There is no such company", text: "The address names a company that is not loaded. Pick another one in the header." });
      const before = stored("company"), company = asked ?? (before && companies[before] ? before : names[0]);
      store("company", company);
      set({ kind: "ready", company });
    } catch (e) { set({ kind: "trouble", ...(portal && silent(e) ? SILENT : { title: "The page did not open", text: (e as Error).message }), again: true }); }
  }, [portal]);
  const lacks = known.kind === "loading" || state.kind === "loading";
  useEffect(() => { if (!lacks) return; const t = setTimeout(load); return () => clearTimeout(t); }, [lacks, asked, load]);

  const address = useCallback((path: string, more?: More) => addressOf(company ?? asked ?? undefined, path, more), [company, asked]);      // the one of the address, until it is known that it is there
  const move = useCallback((path: string, more?: More) => {
    const to = address(path, more), url = new URL(to, location.href);
    setQuiet(url.search ? `${url.pathname}?${url.searchParams}` : url.pathname);
    history.replaceState(null, "", to);
  }, [address]);
  useEffect(() => { leaving.current = false; }, [here]);
  useEffect(() => { if (company && !asked && !leaving.current) { const hash = location.hash; move(pathname, Object.fromEntries(new URLSearchParams(query))); if (hash) history.replaceState(null, "", location.pathname + location.search + hash); } }, [company, asked, move, pathname, query]);

  const go = useCallback((to: string) => new Promise<void>(done => {
    const url = new URL(to, location.href);
    waiting.current.push(done); heights.current.set(location.href, scrollY); back.current = 0;
    if (url.pathname + url.search === location.pathname + location.search) setTurn(t => t + 1);
    router.push(to, { scroll: false });
  }), [router]);
  const visit = useCallback((path: string, more?: More, hash = "") => go(address(path, more) + hash), [go, address]);
  const info = useCallback(() => about.current ??= post("info", {}).catch(e => { about.current = null; throw e; }), []);
  const arrive = useCallback((at: At, me: Me) => { setAt(at); setMe(me); }, []);
  const shown = useCallback((title?: string) => {
    if (title) { document.title = title; setSaid(document.querySelector("#f-main h1")?.textContent || title); }
    const to = location.hash && document.getElementById(decodeURIComponent(location.hash.slice(1)));
    if (to) to.scrollIntoView(); else scrollTo(0, back.current);
    back.current = 0; waiting.current.splice(0).forEach(done => done());
  }, []);

  useEffect(() => {
    const pressed = (e: MouseEvent) => {
      const a = (e.target as Element).closest?.<HTMLAnchorElement>("a[href^='/']"); if (!a) return;
      heights.current.set(location.href, scrollY);
      if (!a.target && !e.button && !e.ctrlKey && !e.metaKey && !e.shiftKey && !e.altKey && a.pathname !== location.pathname) leaving.current = true;
    };
    const returned = () => { back.current = heights.current.get(location.href) ?? 0; };
    document.addEventListener("click", pressed, true); addEventListener("popstate", returned);
    return () => { document.removeEventListener("click", pressed, true); removeEventListener("popstate", returned); };
  }, [go]);
  useEffect(() => { const kept = (e: PageTransitionEvent) => { if (e.persisted) location.reload(); }; addEventListener("pageshow", kept); return () => removeEventListener("pageshow", kept); }, []);      // the browser had kept the whole page, and whoever was here may have signed out
  useEffect(() => {      // a page left open in another tab: if they have signed out, `post` goes to sign in, and if somebody else is here now, it opens again as theirs
    const look = () => { if (who.current && document.visibilityState === "visible") post("desk/companies", {}).then(now => { if (now.id !== who.current) location.reload(); }, () => {}); };
    const every = setInterval(look, LOOKS);
    addEventListener("focus", look); document.addEventListener("visibilitychange", look);
    return () => { clearInterval(every); removeEventListener("focus", look); document.removeEventListener("visibilitychange", look); };
  }, []);
  useEffect(() => { if (first.current) first.current = false; else document.getElementById("f-main")?.focus({ preventScroll: true }); }, [pathname]);
  useEffect(() => { const wide = matchMedia("(max-width: 900px)"), change = () => { if (fold.current) fold.current.open = !wide.matches; }; wide.addEventListener("change", change); return () => wide.removeEventListener("change", change); }, []);
  const group = at?.menu.find(g => g.pages.some(p => p.id === at.group)), shared = !!group && group.pages.length > 1;
  useEffect(() => { if (fold.current) fold.current.open = !narrow() || !!side?.open; }, [side, pathname, shared]);

  useEffect(() => { if (fold.current) fold.current.scrollTop = 0; }, [at?.group]);

  const value = useMemo<Frame>(() => ({ portal, state, companies, turn, address, visit, move, begin: load, say: setSaid, info, arrive, shown, slot, setSide }), [portal, known, state.kind, companies, turn, address, visit, move, load, info, arrive, shown, slot]);
  const screen = pathname.split("/")[1], menu = at?.menu ?? [], ready = state.kind === "ready";

  const account = (name || portal && state.kind === "trouble") && <Account portal={portal} name={me?.name ?? (name || "You")} role={me?.role} profile={ready ? address("/profile") : null} here={screen === "profile"} />;

  return <Context value={value}>
    <a className="skip" href="#f-main">Skip to the page</a>
    {portal && <Portal front={address("/demands")} at={screen === "go" ? pathname.split("/")[2] : undefined} page={pathname}>{account}</Portal>}
    <header className={menuOpen ? "top open" : "top"} onKeyDown={e => { if (e.key === "Escape" && menuOpen) { setMenuOpen(false); bar.current?.focus(); } }}>
      {!portal && <Link className="brand" href={address("/")} aria-current={pathname === "/" ? "page" : undefined}><span>OntAll</span></Link>}
      <button ref={bar} id="f-open" type="button" aria-expanded={menuOpen} aria-controls="f-bar" onClick={() => setMenuOpen(!menuOpen)}>Menu</button>
      <div className="bar" id="f-bar">
        <nav className="nav" aria-label="Main">
          {ready && menu.map(({ name, pages }) => <Fragment key={name}><Link href={address(`/${pages[0].id}`)} prefetch={false} aria-current={pages.some(p => p.id === at?.group) ? pages[0].id === at?.group && at.exact ? "page" : "true" : undefined}>{name}</Link>
            {portal && pages[0].id === "demands" && <Link href={address("/overview")} prefetch={false} aria-current={pathname === "/overview" ? "page" : undefined}>Overview</Link>}</Fragment>)}
        </nav>
        <div className="who">
          {screen !== "go" && (Object.keys(companies).length > 1 || Object.keys(companies).length > 0 && state.kind === "trouble") &&
            <label id="f-l-company"><span>Company</span><select value={company ?? ""} onChange={e => router.push(addressOf(e.target.value, `/${screen}`))}>
              {!company && <option value="" />}{Object.entries(companies).map(([id, name]) => <option key={id} value={id}>{name}</option>)}
            </select></label>}
          {screen !== "how-it-works" && screen !== "go" && <a id="f-help" href={address(`/how-it-works/screens/${!screen || screen === "overview" ? "home" : screen}`)} target="_blank" rel="noopener">Help<span className="only-read"> with this page, in another tab</span></a>}
          {!portal && account}
        </div>
      </div>
    </header>
    <div className="shell">
      <details ref={fold} className="side" id="f-side" open hidden={!side && !shared}>
        <summary>{side?.title || group?.name}</summary>
        <div>
          {shared && <nav className={side ? "group" : undefined} aria-label={group.name}><ul className="list">
            {group.pages.map(p => <li key={p.id}><Link href={address(`/${p.id}`)} prefetch={false} aria-current={p.id === at!.group ? "page" : undefined}><span>{p.name}</span></Link></li>)}
          </ul></nav>}
          <div className="slot" ref={setSlot} />
        </div>
      </details>
      {children}
    </div>
    <p className="only-read" role="status">{said}</p>
  </Context>;
}

/** What a page puts at the side, under the pages of its group. `open`: on a narrow screen, whether it begins open */
export function Side({ title, open = false, children }: { title: string; open?: boolean; children: ReactNode }) {
  const { slot, setSide } = useFrame();
  useEffect(() => { setSide({ title, open }); return () => setSide(null); }, [title, open, setSide]);
  return slot && createPortal(children, slot);
}

/** Elements made by hand, at the side */
export function Nodes({ all }: { all: Node[] }) {
  const box = useRef<HTMLDivElement>(null);
  useLayoutEffect(() => { box.current!.replaceChildren(...all); }, [all]);
  return <div className="slot" ref={box} />;
}
