"use client";
// What this person can do, and the last things in the record about them: /profile.
import { Screen } from "@/frame/screen";
import { askFor } from "@/lib/desk";
import { moment } from "@/lib/words";

type Record = { by: string; what: string; about: string; at: string };

export default function Profile() {
  return <Screen name="profile" load={desk => desk.call<{ can: string[]; record: Record[] }>("home")}>{({ me }, { can, record }) => <>
    <div className="head"><div><h1>{me.name}</h1><p className="note">{me.role}</p></div></div>
    <section className="panel">
      <h2>What you can do</h2>
      {me.only_reads ? <p>You can read what is published, as everybody who works here. To write, sign or decide you need a permission. {askFor(me)}</p> : <ul>{can.map(text => <li key={text}>{text}</li>)}</ul>}
    </section>
    <section className="panel">
      <h2>Your last activity</h2>
      {record.length ? <ul className="rows">{record.map((r, n) => <li key={n} className="row"><span>{r.by} {r.what}: {r.about}</span><time className="note push" dateTime={r.at}>{moment(r.at)}</time></li>)}</ul>
        : <p className="note">Nothing yet. What you do here will be noted.</p>}
    </section>
  </>}</Screen>;
}
