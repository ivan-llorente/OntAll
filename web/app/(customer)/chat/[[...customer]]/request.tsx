"use client";
// What a person will take, as the customer sees it before and after sending it.
import { useRef, useState } from "react";
import { Fold, Lang, Line, Msg, useSend, Ways } from "./shared";
import type { By } from "./speech";
import type { Request, Team } from "./talk";

const join = (...all: string[]) => all.filter(Boolean).join(" ");
/** The card of a request. If it was already sent, because it could not wait, only the language is asked */
export function Requested({ id, r, team }: { id: number; r: Request; team?: Team }) {
  const { talk, say } = Lang(), act = useSend(), [way, setWay] = useState(""), [note, setNote] = useState<string | null>(null), [done, setDone] = useState<{ number?: string; by?: By; team: Team } | null>(null);
  const box = useRef<HTMLDivElement>(null), own = useRef<HTMLTextAreaElement>(null), hours = say.hours(r.when, team), { about } = r;
  const sent = join(say.t("sent", { number: r.number ?? "" }), say.before(r.by));
  if (r.sent && !r.languages) return <Msg id={id} cls="fixed"><Line>{join(hours, sent)}</Line></Msg>;
  const send = () => act.send(async () => {
    const got = await talk.call<NonNullable<typeof done> & { contact?: boolean }>("send", { request: r.id, answers: way || null, text: note?.trim() || undefined });
    setDone(got); talk.change(id, { waits: false }); talk.watch(); talk.after(() => { talk.tell(box.current!.innerText); talk.down(); }); if (got.contact) talk.contact("contact"); else talk.back();
  });
  const end = !done ? "" : r.sent ? say.t("language_noted") : done.number ? join(say.t("sent", { number: done.number }), say.before(done.by)) : say.t("already", { department: say.own(done.team.names) });
  return <Msg id={id} cls="fixed wide"><div className="change" ref={box}>{done ? <div className="stack"><p>{end}</p>{!r.sent && <Line>{hours}</Line>}</div>
    : <form className="stack" onSubmit={e => { e.preventDefault(); send(); }}><p>{r.sent ? sent : say.t("by_person", { department: say.own(r.names) })}</p><Line>{hours}</Line>{r.languages && <Ways all={r.languages} language={r.language} now={way} set={setWay} />}
      {!r.sent && <div className="stack boxed"><h3>{say.t("pass_on")}</h3><dl className="facts">{about.thing && <><dt>{say.t("about")}</dt><dd>{about.thing}</dd></>}{note === null && <><dt>{say.t("you_want")}</dt><dd className="said-text">{about.wants}</dd></>}</dl>
        {note !== null && <label className="field"><span>{say.t("you_want")}</span><textarea ref={own} rows={3} maxLength={4000} value={note} onChange={e => setNote(e.target.value)} /></label>}{about.explained && <Fold title={say.t("explained")}><p className="said-text">{about.explained}</p></Fold>}</div>}
      {act.wrong}<div className="row"><button className="main" disabled={act.busy}>{say.t(r.sent ? "send" : "send_request")}</button>{!r.sent && note === null && <button type="button" onClick={() => { setNote(about.wants); talk.after(() => { own.current?.focus(); talk.down(); }); }}>{say.t("change")}</button>}</div></form>}</div></Msg>;
}
