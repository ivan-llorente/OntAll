"use client";
// The button that takes somebody to the company's sign-on, and then to the page that they wanted.
import { type ReactNode, useEffect, useRef } from "react";

/** The part of the page that a link named (`#…`) is known only by the browser, so it is added when the button is pressed */
export function Go({ to, children }: { to: string; children: ReactNode }) {
  const button = useRef<HTMLAnchorElement>(null);
  useEffect(() => button.current?.focus(), []);
  const whole = () => { const hash = to.includes("#") ? "" : location.hash; button.current!.href = `/sign-in/start?${new URLSearchParams({ to: to + hash })}`; };
  return <a ref={button} className="button main" href={`/sign-in/start?${new URLSearchParams({ to })}`} onClick={whole}>{children}</a>;
}
