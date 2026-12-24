// "Turn into pieces": how much there is to read and about how much it costs, the button, and what goes on meanwhile. The server runs one at a time, and going on does not pay twice.
import { button, link, many, noModel } from "./parts.js";

const WAIT = 1500;
const dollars = n => n < 0.01 ? "less than $0.01" : `about $${n.toFixed(2)}`;
const STATE = { waiting: ["Waiting", "tag"], running: ["Now", "tag wait"], done: ["Done", "tag good"], stopped: ["Stopped", "tag"], failed: ["Failed", "tag bad"] };

/** `given`: {source} or {topic}. `done`: what the page does when it finishes */
export async function turn(desk, given, done) {
  const { make, call, say, alive, address } = desk, node = make("section", "panel boxed", make("h2", "", "Turn into pieces")), box = make("div", "stack"), error = make("p", "wrong");
  error.setAttribute("role", "alert"); node.append(box, error);
  let told = "";

  function steps(s) {
    return make("ol", "rows", ...s.steps.map(x => make("li", "row", make("span", STATE[x.state][1], STATE[x.state][0]),
      make("span", "", x.topic ? x.name : `Reading: ${x.read} of ${many(x.passages, "passage")}`), ...(x.topic && x.state === "done" ? [make("span", "note", x.pieces ? many(x.pieces, "piece") : x.same ? "It already says the same" : "No pieces"), link("Look at them", address(`/sources/review/${encodeURIComponent(x.topic)}`), "push")] : []),
      ...(x.error ? [make("span", "wrong", x.error)] : []))));
  }
  async function follow() {
    let s;
    try { s = await call("extract_state"); error.textContent = ""; } catch (e) { error.textContent = `${e.message} Trying again…`; }
    if (!alive()) return;
    if (!s) return void setTimeout(follow, WAIT * 4);
    if (!s.running) { say("Finished."); return done(); }
    const now = s.steps.at(-1) && s.steps.find(x => x.state === "running"), text = s.stopping ? "Stopping when the call that has begun finishes" : now?.topic ? `Writing about ${now.name}` : "Reading the passages";
    if (text !== told) { told = text; say(text); }
    const halt = button("Stop", async () => { halt.disabled = true; try { await call("extract_stop"); } catch (e) { error.textContent = e.message; } }); halt.disabled = s.stopping;
    const kept = document.activeElement?.textContent === "Stop" && box.contains(document.activeElement);
    box.replaceChildren(make("p", "", `${text}…`), steps(s), make("div", "row", halt, make("span", "note", "You can leave this page. What is done is kept.")));
    if (kept) halt.focus();
    setTimeout(follow, WAIT);
  }
  async function plan() {
    const p = await call("extract_plan", given), s = await call("extract_state");
    if (s.running) { box.append(make("p", "", "Reading the passages…")); return void follow(); }
    const cost = p.cost == null ? "Price not known yet" : dollars(p.cost), inside = [];
    if (p.nothing) inside.push(make("p", "", p.passages ? "All its passages have been read, and there is nothing new to write." : "No passage of it counts today, so nothing comes out of it."));
    else {
      inside.push(make("p", "", [p.to_read && `${many(p.to_read, "passage")} to read`, p.to_write && `${many(p.to_write, "passage")} already read, to write ${many(p.topics, "topic")}`].filter(Boolean).join(", ") + `. ${cost}${p.cost != null || !p.engine.ready ? "" : ": it will be after the first time"}.`));
      if (!p.engine.ready) inside.push(noModel(p.engine));
      else if (p.busy) inside.push(make("p", "notice", "Another test is running now. Wait until it finishes."));
      else {
        const go = button("Turn into pieces", async () => { go.disabled = true; error.textContent = ""; try { await call("extract_start", given); box.replaceChildren(make("p", "", "Reading the passages…")); say("Reading the passages…"); follow(); } catch (e) { go.disabled = false; error.textContent = e.message; } }, "main");
        inside.push(make("div", "row", go));
      }
      inside.push(make("p", "note", `The AI (${p.engine.model}) reads them and writes a draft for each topic. Somebody has to sign it: nothing reaches customers yet.`));
    }
    if (p.waiting) inside.push(make("p", "note", `${many(p.waiting, "source")} cannot be used until somebody says how much ${p.waiting === 1 ? "it weighs" : "they weigh"}.`));
    const mine = s.run && s.steps.filter(x => ["failed", "stopped"].includes(x.state));
    if (mine?.length && !p.nothing) inside.unshift(make("div", "notice", make("p", "", `The last time it did not finish. ${mine.find(x => x.error)?.error ?? ""} If you start again, it goes on from there.`)));
    box.replaceChildren(...inside);
  }
  try { await plan(); } catch (e) { error.textContent = e.message; }
  return node;
}
