"use client";
// The customer's page: the header with the language and the person, what has been said, and the box to write. Its fixed texts come from the company's cards, in every language, and never from the model.
import { useEffect, useLayoutEffect, useRef, useState, useSyncExternalStore } from "react";
import { Message } from "./messages";
import { Context, Lang, Simulated } from "./shared";
import type { Page } from "./speech";
import { speech } from "./speech";
import { Talk } from "./talk";

export function Chat() {
  const [talk] = useState(() => new Talk()), now = useSyncExternalStore(talk.listen, () => talk.now, () => talk.now), { page, items, busy, told, language, market, open } = now;
  const text = useRef<HTMLTextAreaElement>(null), say = page && open ? speech(page, language, market) : null;
  useEffect(() => { talk.begin(); }, [talk]);
  useEffect(() => { if (!page) return; document.documentElement.lang = say ? language : "en"; document.title = say ? `${page.name}, ${say.t("assistant")}` : page.name; }, [page, open, language]);
  useLayoutEffect(() => { const box = text.current; if (!box) return; box.style.height = ""; if (box.value) box.style.height = `${box.scrollHeight + 2}px`; }, [now.text]);
  const last = items.at(-1)?.id;
  useEffect(() => { if (open) talk.down(); }, [last]);
  useEffect(() => talk.painted());
  const visitor = !!page?.as, urgent = page?.urgent, named = say && `${say.t("language")}: ${say.t("language_name")}`;
  return <Context value={say && { talk, say, now }}>
    {say && <header id="top"><h1><b id="company">{page!.name}</b> <span id="assistant">{say.t("assistant")}</span></h1>
      <div className="row"><button id="language" type="button" aria-haspopup="dialog" aria-label={named!} onClick={() => talk.set({ choosing: "language" })}>{say.t("language_name")}</button><button id="person" type="button" aria-label={`${say.t("person")}: ${say.t("ask_person")}`} onClick={() => talk.person({})}>{say.t("person")}</button></div></header>}
    <main id="said" tabIndex={-1}>{now.missing ? <p className="notice">{now.missing}</p> : page && !say ? <Pick page={page} wrong={!!talk.customer} /> : items.map(x => <Message key={x.id} item={x} />)}</main>
    {say && <footer id="foot"><form id="form" onSubmit={e => { e.preventDefault(); talk.send(); }}><label className="only-read" htmlFor="text">{say.t("write")}</label>
        <textarea id="text" ref={text} rows={1} placeholder={say.t("write")} value={now.text} onChange={e => talk.set({ text: e.target.value })} onKeyDown={e => { if (e.key === "Enter" && !e.shiftKey && !e.nativeEvent.isComposing) { e.preventDefault(); talk.send(); } }} /><button id="send" className="main" aria-disabled={busy || undefined}>{say.t("send")}</button></form>
      <div className="row">{urgent && (!visitor || urgent.options.length > 0) && <button id="theft" type="button" onClick={() => talk.theft()}>{say.t("theft")}{urgent.all_day && `, ${say.t("all_day")}`}</button>}
        {visitor && market && <button id="country" type="button" aria-haspopup="dialog" onClick={() => { if (!busy) talk.set({ choosing: "country" }); }}>{say.t("country", { market: say.country() })}</button>}
        {!(visitor && market) && <p id="contract" className="note small">{visitor ? say.t("not_signed_in") : say.t("contract", { market: say.country() })}</p>}{visitor && <a id="enter" className="button" href={at("/chat", page!)}>{say.t("sign_in")}</a>}</div></footer>}
    {say && <Choose />}
    <p id="told" className="only-read" role="status"><span lang={told.lang}>{told.text}</span></p></Context>;
}

const at = (path: string, page: Page, more = {}) => `${path}?${new URLSearchParams({ company: page.company, ...more })}`;
/** Who is it: the sign-in is simulated, so this part is for whoever tests, and in English */
const Pick = ({ page, wrong }: { page: Page; wrong: boolean }) => <div className="stack"><h1>{page.name}</h1><p>{wrong ? "There is no such customer. Pick another one." : "Simulated sign-in: which customer are you?"}</p>
  {page.customers.length ? <ul className="list">{page.customers.map(c => <li key={c.id}><a href={at(`/chat/${encodeURIComponent(c.id)}`, page)}><span>{c.name}</span><span>{c.market}</span></a></li>)}</ul> : <p>This company has no customers. Run: uv run python load.py</p>}
  <ul className="list">{[["visitor", "I am not a customer or have not signed in"], ["representative", "I am writing for another person"]].map(([as, text]) => <li key={as}><a href={at("/chat", page, { as })}>{text}</a></li>)}</ul><Simulated><a href={at("/bench", page)}>Test bench</a></Simulated></div>;

/** The language of the replies and of the page or, for whoever has not signed in, the country */
function Choose() {
  const { talk, say, now } = Lang(), box = useRef<HTMLDialogElement>(null), { choosing, page, fixed, market, language, busy } = now;
  useEffect(() => {
    if (choosing && !box.current!.open) { box.current!.showModal(); box.current!.querySelector<HTMLElement>("[aria-pressed=true]")?.focus(); }
    if (!choosing && box.current!.open) box.current!.close();
  }, [choosing]);
  const speak = (to: string | null) => { talk.set({ fixed: to, choosing: null }); talk.speak(to ?? language); talk.after(() => document.getElementById("language")!.focus()); };
  const one = (to: string) => <li key={to}><button type="button" className="pick" lang={to} aria-pressed={fixed === to} onClick={() => speak(to)}>{page!.texts.language_name[to]}</button></li>;
  const live = (to: string) => { talk.set({ choosing: null }); talk.after(() => talk.write()); if (to !== market && !busy) talk.country(to); };
  const { here, others } = page!.languages;
  return <dialog id="choose" ref={box} aria-labelledby="choose-title" onClose={() => talk.set({ choosing: null })}>{choosing && <><h2 id="choose-title">{say.t(choosing === "country" ? "which_country" : "language")}</h2>
    {choosing === "country" ? <ul className="list">{Object.entries(page!.markets!).map(([m, names]) => <li key={m}><button type="button" className="pick" aria-pressed={m === market} onClick={() => live(m)}>{say.own(names)}</button></li>)}</ul>
      : <><ul className="list"><li><button type="button" className="pick" aria-pressed={fixed === null} onClick={() => speak(null)}>{say.t("my_language")}</button></li>{here.map(one)}</ul>{!!others.length && <ul className="list more">{others.map(one)}</ul>}</>}
    <button type="button" onClick={() => box.current!.close()}>{say.t("close")}</button></>}</dialog>;
}
