"use client";
// Who has signed in, in the header: a button with their name that opens their profile and signing out.
import Link from "next/link";
import { useEffect, useRef, useState } from "react";

/** `profile`: its address, if a company is open. `here`: it is the page that is open */
/** `portal`: it is in the bar of the portal, where the other web has it the same, and what they are here is said inside */
export function Account({ name, role, profile, here, portal }: { name: string; role?: string; profile: string | null; here: boolean; portal?: boolean }) {
  const [open, setOpen] = useState(false), box = useRef<HTMLDivElement>(null), button = useRef<HTMLButtonElement>(null);
  useEffect(() => {
    if (!open) return;
    const outside = (e: PointerEvent) => { if (!box.current?.contains(e.target as Node)) setOpen(false); };
    document.addEventListener("pointerdown", outside);
    return () => document.removeEventListener("pointerdown", outside);
  }, [open]);
  return <div className={portal ? "account" : "pick"} id="f-l-person" ref={box} onBlur={e => { if (e.relatedTarget && !e.currentTarget.contains(e.relatedTarget)) setOpen(false); }}
    onKeyDown={e => { if (e.key === "Escape" && open) { e.stopPropagation(); setOpen(false); button.current?.focus(); } }}>
    <button ref={button} id="f-person" type="button" title={role ? `${name}, ${role}` : name} aria-label={portal ? `${name}, your account` : undefined} aria-expanded={open} aria-controls="f-account" onClick={() => setOpen(!open)}>{portal ? <i aria-hidden="true">{name.slice(0, 1)}</i> : <small>{role ?? "Signed in"}</small>}<span>{name}</span></button>
    <div id="f-account" hidden={!open}>
      {portal && role && <p className="note small">{role}</p>}
      {profile && <Link id="f-profile" href={profile} prefetch={false} aria-current={here ? "page" : undefined} onClick={() => setOpen(false)}>Profile</Link>}
      {/* a form that leaves the page whole, so that nothing of it stays in the browser. It is not asked twice: nothing is lost */}
      <form method="post" action="/sign-out"><button type="submit">Sign out</button></form>
    </div>
  </div>;
}
