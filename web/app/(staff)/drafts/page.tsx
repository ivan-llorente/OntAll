"use client";
// The drafts: changes of the content that customers do not see yet, /drafts, with ?whose=all for those of everybody.
import { useState } from "react";
import { Screen } from "@/frame/screen";
import type { Desk } from "@/lib/desk";
import { many } from "@/lib/words";
import { Choices, Table } from "@/parts/parts";
import { To } from "@/parts/to";
import { hour, Trail } from "./shared";

type Row = { id: number; title: string; state: "open" | "in_review" | "returned" | "scheduled"; on?: string; mine: boolean; author?: string; pieces: number; updated: string };
const waits = (d: Row) => ({ open: "", in_review: "Waiting for a signature", returned: "Sent back", scheduled: d.on ? `Signed, for ${hour(`${d.on}T12:00`)}` : "Signed, not published yet" })[d.state];
const list = async (desk: Desk, mine: boolean) => { const { drafts } = await desk.call<{ drafts: Row[] }>("draft_list", { mine }); desk.say(many(drafts.length, "draft")); return { mine, drafts }; };

export default () => <Screen name="drafts" load={desk => list(desk, new URLSearchParams(location.search).get("whose") !== "all")}>{(desk, first) => <Drafts desk={desk} first={first} />}</Screen>;

function Drafts({ desk, first }: { desk: Desk; first: { mine: boolean; drafts: Row[] } }) {
  const [{ mine, drafts }, setData] = useState(first);
  async function pick(mine: boolean) { try { const got = await list(desk, mine); if (!desk.alive()) return; setData(got); desk.move("/drafts", { whose: mine ? "" : "all" }); } catch (e) { desk.say((e as Error).message); } }
  return <>
    <div><Trail /><div className="head"><div><h1>Drafts</h1><p className="note">Changes that customers do not see yet.</p></div><div className="row"><To className="button" href="/inbox">Inbox</To><To className="button main" href="/drafts/new">Write a new one</To></div></div></div>
    <Choices label="Whose drafts" all={[[true, "Yours"], [false, "Everybody's"]]} now={mine} pick={pick} />
    <div className="stack wide">{drafts.length ? <Table heads={["Draft", "By", "Pieces changed", "Last change"]} rows={drafts.map(d => ({ key: d.id, cells: [<><To href={`/drafts/${d.id}`}>{d.title}</To>{d.state !== "open" && <span className="tag wait">{waits(d)}</span>}</>, d.mine ? "You" : d.author || "The AI", d.pieces, hour(d.updated)] }))} />
      : <div className="empty"><p>{mine ? "You have no drafts. Open any piece of the content and press Change." : "Nobody has a draft now."}</p><To className="button" href="/content">See the content</To></div>}</div>
  </>;
}
