"use client";
// What this person can do, and the last things in the record about them: /profile.
import { Screen } from "@/frame/screen";

type Record = { by: string; what: string; about: string; at: string };
const when = (at: string) => new Date(at).toLocaleString("en-GB", { day: "numeric", month: "short", year: "numeric", hour: "2-digit", minute: "2-digit", timeZoneName: "short" });

export default function Profile() {
  return <Screen name="profile" load={desk => desk.call<{ can: string[]; record: Record[] }>("home")}>{({ me }, { can, record }) => <>
    <div className="head"><div><h1>{me!.name}</h1><p className="note">{me!.role}</p></div></div>
    <section className="panel">
      <h2>What you can do</h2>
      {can.length ? <ul>{can.map(text => <li key={text}>{text}</li>)}</ul> : <p>You have no permissions now. Ask the access administrator.</p>}
    </section>
    <section className="panel">
      <h2>Your last activity</h2>
      {record.length ? <ul className="rows">{record.map((r, n) => <li key={n} className="row"><span>{r.by} {r.what}: {r.about}</span><time className="note push" dateTime={r.at}>{when(r.at)}</time></li>)}</ul>
        : <p className="note">Nothing yet. What you do here will be noted.</p>}
    </section>
  </>}</Screen>;
}
