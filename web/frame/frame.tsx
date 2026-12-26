"use client";
// The frame of every page of the staff: the header, the side and, inside, the page of the address.
// It knows the company and the person chosen. The server checks every permission: here nothing is decided.
import Link from "next/link";
import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { createContext, type ReactNode, useCallback, useContext, useEffect, useLayoutEffect, useMemo, useRef, useState } from "react";
import { createPortal } from "react-dom";
import { addressOf, type Group, type Me, type More, type Person, type Place, post, store, stored } from "@/lib/desk";
import { Logo, type Product, PRODUCTS } from "@/parts/product";
import { Switcher } from "./switcher";
import { Who } from "./who";

type Ready = { kind: "ready"; company: string; person: string | null; people: Person[]; places: Place[]; everything: Group[] };
export type State = { kind: "loading" } | { kind: "trouble"; title: string; text: string; again?: boolean } | { kind: "empty" } | Ready;
type Known = State & { asked?: string | null };
type At = { screen: string; group: string; exact: boolean; menu: Group[] };

type Frame = {
  state: State; companies: Record<string, string>;
  /** It grows each time that a page has to be opened again */ turn: number;
  address: (path: string, more?: More) => string; visit: (path: string, more?: More, hash?: string) => Promise<void>; move: (path: string, more?: More) => void;
  begin: () => Promise<void>; say: (text: string) => void; info: () => Promise<any>; choose: () => void;
  /** Which page is open, for the menu */ arrive: (at: At, me: Me | null) => void;
  /** It has been painted: its title, and where to look */ shown: (title?: string) => void;
  slot: HTMLElement | null; setSide: (side: { title: string; open: boolean } | null) => void;
};
const Context = createContext<Frame | null>(null);
export const useFrame = () => useContext(Context)!;

const narrow = () => matchMedia("(max-width: 900px)").matches;

export function Frame({ children }: { children: ReactNode }) {
  const pathname = usePathname(), query = useSearchParams().toString(), here = query ? `${pathname}?${query}` : pathname, asked = new URLSearchParams(query).get("company"), router = useRouter();
  const [known, setKnown] = useState<Known>({ kind: "loading" }), [companies, setCompanies] = useState<Record<string, string>>({});
  const [turn, setTurn] = useState(0), [seen, setSeen] = useState(here), [quiet, setQuiet] = useState("");      // `quiet`: an address that has changed without opening anything
  const [at, setAt] = useState<At | null>(null), [me, setMe] = useState<Me | null>(null), [menuOpen, setMenuOpen] = useState(false), [said, setSaid] = useState("");
  const [side, setSide] = useState<{ title: string; open: boolean } | null>(null), [slot, setSlot] = useState<HTMLElement | null>(null);
  const [last, setLast] = useState<Product | null>("assistant");
  const bar = useRef<HTMLButtonElement>(null), who = useRef<{ open: () => void }>(null), fold = useRef<HTMLDetailsElement>(null);
  const waiting = useRef<(() => void)[]>([]), heights = useRef(new Map<string, number>()), back = useRef(0), about = useRef<Promise<any> | null>(null), order = useRef(0), first = useRef(true), leaving = useRef(false);      // `leaving`: a link has been pressed. Changing the address now would stop it

  if (here !== seen) {      // while painting, so that the page of the new address already gets the new turn
    setSeen(here);
    if (here !== quiet) { setTurn(turn + 1); setMenuOpen(false); }
  }
  const state: State = known.kind === "loading" || known.asked === asked || known.kind === "ready" && (!asked || known.company === asked) ? known : { kind: "loading" };      // the address is already of another company
  const company = state.kind === "ready" ? state.company : undefined;

  const load = useCallback(async () => {      // the company, and who there is in it
    const now = ++order.current, asked = new URLSearchParams(location.search).get("company"), set = (state: State) => { if (now === order.current) { setKnown({ ...state, asked }); setTurn(t => t + 1); } };
    try {
      const { companies } = await post("desk/companies", {}), names = Object.keys(companies);
      if (now !== order.current) return;
      setCompanies(companies);
      if (!names.length) return set({ kind: "empty" });
      if (asked && !companies[asked]) return set({ kind: "trouble", title: "There is no such company", text: "The address names a company that is not loaded. Pick another one in the header." });
      const before = stored("company"), company = asked ?? (before && companies[before] ? before : names[0]);
      store("company", company);
      const { people, groups: places, menu } = await post("desk/sign_in", { company }), last = stored(`person-${company}`);
      set({ kind: "ready", company, people, places, everything: menu, person: people.some((p: Person) => p.id === last) ? last : null });
    } catch (e) { set({ kind: "trouble", title: "The page did not open", text: (e as Error).message, again: true }); }
  }, []);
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
  const choose = useCallback(() => { setMenuOpen(true); setTimeout(() => who.current?.open()); }, []);
  const arrive = useCallback((at: At, me: Me | null) => { setAt(at); setMe(me); }, []);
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
  useEffect(() => { if (first.current) first.current = false; else document.getElementById("f-main")?.focus({ preventScroll: true }); }, [pathname]);
  useEffect(() => { const wide = matchMedia("(max-width: 900px)"), change = () => { if (fold.current) fold.current.open = !wide.matches; }; wide.addEventListener("change", change); return () => wide.removeEventListener("change", change); }, []);
  const group = at?.menu.find(g => g.pages.some(p => p.id === at.group)), shared = !!group && group.pages.length > 1;
  useEffect(() => { if (fold.current) fold.current.open = !narrow() || !!side?.open; }, [side, pathname, shared]);

  useEffect(() => { if (fold.current) fold.current.scrollTop = 0; }, [at?.group]);

  const value = useMemo<Frame>(() => ({ state, companies, turn, address, visit, move, begin: load, say: setSaid, info, choose, arrive, shown, slot, setSide }), [known, state.kind, companies, turn, address, visit, move, load, info, choose, arrive, shown, slot]);
  const screen = pathname.split("/")[1], menu = at?.menu ?? (state.kind === "ready" ? state.everything : []), ready = state.kind === "ready" ? state : null;
  const mine = menu.find(g => g.pages.some(p => p.id === (at && at.screen === screen ? at.group : screen))), of: Product | null | undefined = screen === "" ? null : screen === "assistant" ? "assistant" : mine?.product ?? undefined;      // undefined: a page of both, such as the rules
  useEffect(() => { if (of !== undefined) { setLast(of); store("product", of); } }, [of]);
  useEffect(() => { setLast(stored("product") === "flows" ? "flows" : "assistant"); }, []);      // for whoever opens a page of both by its address
  const product = of === undefined ? last : of;      // there you are still in the product from which you came
  const front = screen === "" && state.kind !== "trouble";      // the home page explains the products: which company and who you are is asked inside them
  const pick = (id: string | null) => { if (!ready) return; store(`person-${ready.company}`, id); setKnown({ ...ready, person: id, asked }); };

  return <Context value={value}>
    <a className="skip" href="#f-main">Skip to the page</a>
    {front ? <header className="top quiet">
      <Link className="brand" href={address("/")} aria-current="page"><Logo /><span>OntAll</span></Link>
      <nav className="nav" aria-label="Main">{ready && PRODUCTS.map(p => <Link key={p.id} href={address(p.front)} prefetch={false}>{p.name}</Link>)}<Link href={address("/how-it-works")} prefetch={false}>How it works</Link></nav>
    </header> : <header className={menuOpen ? "top open" : "top"} onKeyDown={e => { if (e.key === "Escape" && menuOpen) { setMenuOpen(false); bar.current?.focus(); } }}>
      <Link className="brand" href={address("/")} aria-current={pathname === "/" ? "page" : undefined}><span>OntAll</span></Link>
      <Switcher now={product} menu={menu} front={address} both={!!ready} />
      <button ref={bar} id="f-open" type="button" aria-expanded={menuOpen} aria-controls="f-bar" onClick={() => setMenuOpen(!menuOpen)}>Menu</button>
      <div className="bar" id="f-bar">
        <nav className="nav" aria-label="Main">
          {ready && menu.filter(g => !g.product || g.product === product).map(({ name, pages }) => <Link key={name} href={address(`/${pages[0].id}`)} prefetch={false} aria-current={pages.some(p => p.id === at?.group) ? pages[0].id === at?.group && at.exact ? "page" : "true" : undefined}>{name}</Link>)}
        </nav>
        <div className="who">
          {(Object.keys(companies).length > 1 || Object.keys(companies).length > 0 && state.kind === "trouble") &&
            <label id="f-l-company"><span>Company</span><select value={company ?? ""} onChange={e => router.push(addressOf(e.target.value, `/${screen}`))}>
              {!company && <option value="" />}{Object.entries(companies).map(([id, name]) => <option key={id} value={id}>{name}</option>)}
            </select></label>}
          {!!ready?.people.length &&
            <Who key={ready.company} ref={who} people={ready.people} groups={ready.places} person={ready.person} company={ready.company} chosen={pick} />}

          {screen !== "how-it-works" && <a id="f-help" href={address(`/how-it-works/screens/${screen || "home"}`)} target="_blank" rel="noopener">Help<span className="only-read"> with this page, in another tab</span></a>}
          {me && ready?.person && <Link id="f-profile" href={address("/profile")} prefetch={false} aria-current={screen === "profile" ? "page" : undefined}>Profile</Link>}
        </div>
      </div>
    </header>}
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
