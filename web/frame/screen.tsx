"use client";
// A page of the staff: it asks the server whether this person may open it, brings its data and shows it, or says why not.
import { usePathname } from "next/navigation";
import { createContext, type ReactNode, useContext, useEffect, useState } from "react";
import type { Desk, Me } from "@/lib/desk";
import { post } from "@/lib/desk";
import { type State, useFrame } from "./frame";

const DeskContext = createContext<Desk | null>(null);
export const useDesk = () => useContext(DeskContext)!;
/** What the address says after the page: /content/article/a.b gives ["article", "a.b"] */
export const useRest = () => usePathname().split("/").slice(2).filter(Boolean).map(x => { try { return decodeURIComponent(x); } catch { return x; } });
type Work = { name: string; run: () => void };

/** A page that cannot be shown says why, and what to do if there is something */
export function Tell({ title, text, work }: { title: string; text: string; work?: Work }) {
  return <main className="page" id="f-main" tabIndex={-1}>
    <div className="head"><h1>{title}</h1></div>
    <div className="notice" role="alert"><p>{text}</p>{work && <button type="button" className="main" onClick={work.run}>{work.name}</button>}</div>
  </main>;
}
export const Loading = () => <main className="page" id="f-main" tabIndex={-1} aria-busy><div className="loading"><span className="only-read">Loading…</span></div></main>;

type Trouble = { title: string; text: string; work?: Work; name?: string };
type Frame = ReturnType<typeof useFrame>;

/** Opens the page `screen` for the person chosen: its desk and its name, or what to say if it does not open. null: it is no longer wanted */
async function enter(frame: Frame, state: Extract<State, { kind: "ready" }>, screen: string, exact: boolean, alive: () => boolean): Promise<{ desk: Desk; name: string } | Trouble | null> {
  const { company, person } = state, me: Me | null = person ? await post("desk/me", { company }, person) : null, menu = me?.menu ?? state.everything;
  if (!alive()) return null;
  frame.arrive({ screen, group: screen, exact, menu }, me);
  const found = screen === "profile" ? { name: "Profile", ready: true, person: true } : await post("desk/screen", { company, screen }, person);
  if (!alive()) return null;
  if (found.inside) frame.arrive({ screen, group: found.inside, exact: false, menu }, me);      // a page inside another one is marked in the menu as that one
  if (!found.ready) return { title: found.name, text: "This page is not built yet." };
  if (found.person && !me) return state.people.length
    ? { name: found.name, title: "Who are you?", text: `${found.name} depends on what each person may do. Pick somebody of the staff in the header: the sign-in is simulated.`, work: { name: "Choose", run: frame.choose } }
    : { title: "Nobody works here yet", text: "This company has no staff. Add them in people.yaml, in its folder, and run: uv run python load.py" };
  const { address, visit, move, begin, say } = frame;
  return { name: found.name, desk: {
    company, companyName: frame.companies[company], me, menu, address, visit, begin, say, alive,
    move: (path, more) => { if (alive()) move(path, more); },
    call: (name, body = {}) => post(`desk/${name}`, { company, ...body }, person), api: (name, body = {}) => post(name, { company, ...body }, person),
    info: async () => { const about = await frame.info(); return { model: about.model, ...about.companies[company] }; } } };
}

/** Runs `open` each time that this page has to be opened, and says what stopped it. `open` brings what the page needs; while it does, what there was stays */
export function useOpen<T>(screen: string, exact: boolean, open: (desk: Desk) => Promise<T>) {
  const frame = useFrame(), { state, turn } = frame, [again, setAgain] = useState(0);
  const [now, setNow] = useState<{ trouble?: Trouble; desk?: Desk; name: string; data?: T; turn: number } | null>(null), [busy, setBusy] = useState(true);
  useEffect(() => {
    let on = true;
    const alive = () => on, retry = { name: "Try again", run: () => setAgain(n => n + 1) };
    async function run() {
      if (state.kind === "loading") return;
      if (state.kind === "empty") return setNow({ name: screen, turn, trouble: { title: "Nothing is loaded", text: "Run: uv run python load.py", work: { name: "Try again", run: frame.begin } } });
      if (state.kind === "trouble") return setNow({ name: screen, turn, trouble: { ...state, work: state.again ? { name: "Try again", run: frame.begin } : undefined } });
      let name = "This page did not open";
      try {
        const found = await enter(frame, state, screen, exact, alive);
        if (!found || !on) return;
        if (!("desk" in found)) return setNow({ name: found.name ?? found.title, trouble: found, turn });
        name = found.name;
        const data = await open(found.desk);
        if (on) setNow({ ...found, data, turn });
      } catch (e) {
        if (on) setNow({ name, turn, trouble: { title: name, text: (e as Error).message, work: [400, 403].includes((e as { status?: number }).status ?? 0) ? undefined : retry } });
      }
    }
    setBusy(true);
    const t = setTimeout(() => run().finally(() => { if (on && state.kind !== "loading") setBusy(false); }));      // React runs each effect twice while developing: only the second one asks
    return () => { on = false; clearTimeout(t); };
  }, [state, turn, screen, again]);      // `frame` and `open` change with these
  useEffect(() => {
    if (!now) return;
    const company = state.kind === "ready" ? frame.companies[state.company] : null, heading = document.querySelector("#f-main h1")?.textContent;
    const title = !screen && !now.trouble ? "OntAll" : heading && !now.trouble ? heading : now.name;
    frame.shown(company ? `${title}, ${company}` : "OntAll");
  }, [now]);
  return { now, busy };
}

type Kind = "front" | "fill";
/** A page in React. `load` brings its data, and `children` paints it. `exact`: false for what is inside the page `name`. `kind`: "front" goes from side to side, "fill" is as tall as the window. It may depend on the data */
export function Screen<T>({ name, exact = true, kind, load, empty, children }: { name: string; exact?: boolean; kind?: Kind | ((data: T) => Kind | undefined); load: (desk: Desk) => Promise<T>; empty?: ReactNode; children: (desk: Desk, data: T) => ReactNode }) {
  const { state } = useFrame(), { now, busy } = useOpen(name === "home" ? "" : name, exact, load), look = typeof kind !== "function" ? kind : now?.data && kind(now.data), cls = look ? `page ${look}` : "page";
  if (state.kind === "empty" && empty) return <main className={cls} id="f-main" tabIndex={-1}>{empty}</main>;
  if (!now) return <Loading />;
  if (now.trouble) return <Tell {...now.trouble} />;
  return <main className={cls} id="f-main" tabIndex={-1} aria-busy={busy || undefined}><DeskContext key={now.turn} value={now.desk!}>{children(now.desk!, now.data!)}</DeskContext></main>;
}

/** For the pages that do not need permission nor data, as the documentation: only the menu has to know where it is */
export function Arrive({ screen, exact }: { screen: string; exact: boolean }) {
  const { state, arrive } = useFrame();
  useEffect(() => {
    if (state.kind !== "ready") return;
    let on = true;
    const { company, person, everything } = state, t = setTimeout(async () => {
      const me: Me | null = person ? await post("desk/me", { company }, person).catch(() => null) : null;
      if (on) arrive({ screen, group: screen, exact, menu: me?.menu ?? everything }, me);
    });
    return () => { on = false; clearTimeout(t); };
  }, [state, screen, exact, arrive]);
  return null;
}
