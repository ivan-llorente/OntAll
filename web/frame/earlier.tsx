"use client";
// The pages of screens/, which are not in React yet: each module exports show(box, desk, ...rest), which fills `box` with elements.
// `rest` is what the address says after the page. If it also exports `fill`, the page is as tall as the window and its panes scroll by themselves.
import { usePathname } from "next/navigation";
import { useLayoutEffect, useRef } from "react";
import { make, options } from "@/screens/dom.js";
import { SCREENS, type ScreenName } from "@/screens";
import { Nodes, Side } from "./frame";
import { Loading, Tell, useOpen } from "./screen";

type Brought = { side: { title: string; nodes: Node[]; open: boolean } | null; nodes: Node[]; kind: string; shown?: () => void };
const parts = (path: string) => path.replace(/\/+$/, "").split("/").slice(2).map(x => { try { return decodeURIComponent(x); } catch { return x; } });

export function Earlier({ screen }: { screen: ScreenName }) {
  const path = usePathname(), main = useRef<HTMLElement>(null);
  const { now, busy } = useOpen<Brought>(screen, !parts(path).length, async desk => {
    const page = await SCREENS[screen](), box = make("div") as HTMLDivElement;
    let side: Brought["side"] = null;
    await page.show(box, { ...desk, make, options, side: (title: string, nodes: Node[], open = false) => { side = { title, nodes, open }; } }, ...parts(location.pathname));
    return { side, nodes: [...box.childNodes], kind: page.fill ? "page fill" : "page", shown: page.shown };
  });
  const d = now?.data;
  useLayoutEffect(() => { if (d) { main.current!.replaceChildren(...d.nodes); d.shown?.(); } }, [d]);
  if (!now) return <Loading />;
  if (now.trouble) return <Tell {...now.trouble} />;
  return <>
    {d!.side && <Side title={d!.side.title} open={d!.side.open}><Nodes all={d!.side.nodes} /></Side>}
    <main ref={main} className={d!.kind} id="f-main" tabIndex={-1} aria-busy={busy || undefined} />
  </>;
}
