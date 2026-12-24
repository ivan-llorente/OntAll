"use client";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { useFrame } from "@/frame/frame";

const TOUR = ["top", "idea", "life", "graph", "cards", "reads", "gate", "person", "wrong", "rag", "machine", "known", "change", "faq"];      // the parts of the tour were at /how-it-works, and somebody may have saved a link

export function SavedTour() {
  const router = useRouter(), { address } = useFrame();
  useEffect(() => { const part = location.hash.slice(1); if (TOUR.includes(part)) router.replace(`${address("/how-it-works/tour")}#${part}`); }, [router, address]);
  return null;
}

/** The parts of the page, beside it on a wide screen, with the one that is being read */
export function OnThisPage({ all }: { all: { id: string; text: string }[] }) {
  const [now, setNow] = useState(all[0].id);
  useEffect(() => {
    const look = () => {
      const passed = all.filter(h => (document.getElementById(h.id)?.getBoundingClientRect().top ?? Infinity) < innerHeight / 3), end = scrollY > 0 && innerHeight + scrollY >= document.documentElement.scrollHeight - 2;
      setNow((end ? all.at(-1) : passed.at(-1) ?? all[0])!.id);
    };
    look(); addEventListener("scroll", look, { passive: true });
    return () => removeEventListener("scroll", look);
  }, [all]);
  return <nav className="here" aria-label="On this page"><h2>On this page</h2><ul>{all.map(h => <li key={h.id}><a href={`#${h.id}`} aria-current={h.id === now ? "true" : undefined}>{h.text}</a></li>)}</ul></nav>;
}
