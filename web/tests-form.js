// How a test is written, for the page that corrects one and for the one that writes a new one: what a reply has to say, and the replies that it must accept and refuse.
import { make, options } from "./frame.js";
import { button } from "./parts.js";

const WAYS = [["must", "It says"], ["any", "It says one of these"], ["must_not", "It does not say"], ["none", "It does not say any of these"]];
const label = (c, units) => typeof c === "string" ? c : `${c.figure}${c.unit ? ` ${units.find(u => u.id === c.unit)?.name ?? c.unit}` : ""}${c.words === false ? " (only in figures)" : ""}`;

/** The conditions, one under another. `changed` is called when one changes. `read()` gives them as the server wants them, `write()` puts others */
export function conditions(units, start, changed) {
  const node = make("div", "stack"), list = make("div", "stack");
  let rows = [];
  const open = body => { rows = ["must", "must_not"].flatMap(side => (body[side] || []).map(c => row(side, c))); };
  function row(side, c) {
    const several = typeof c === "object" && "any" in c, figure = typeof c === "object" && !several;
    return { way: several ? side === "must" ? "any" : "none" : side, what: figure ? "figure" : "words", figure: figure ? String(c.figure) : "", unit: figure ? c.unit || "" : "", inWords: figure ? c.words !== false : true,
      text: typeof c === "string" ? c : "", lines: several ? c.any.map(x => label(x, units)).join("\n") : "", known: new Map(several ? c.any.filter(x => typeof x === "object").map(x => [label(x, units), x]) : []) };
  }
  const paint = focus => {
    list.replaceChildren(...rows.map((r, n) => {
      const several = r.way === "any" || r.way === "none", way = make("select"), out = [make("label", "field", "Condition", way)];
      options(way, WAYS, r.way); way.onchange = () => { const was = several; r.way = way.value; if (!was && !r.lines) r.lines = r.what === "words" ? r.text : ""; paint([n, 0]); changed(); };
      if (several) {
        const lines = make("textarea"); lines.rows = 3; lines.value = r.lines; lines.maxLength = 4000; lines.oninput = () => { r.lines = lines.value; changed(); };
        out.push(make("label", "field grow", "Words in the language of the reply, one way of saying it on each line", lines));
      } else {
        const what = make("select"); options(what, [["figure", "A figure"], ["words", "Words"]], r.what); what.onchange = () => { r.what = what.value; paint([n, 1]); changed(); };
        out.push(make("label", "field", "What", what));
        if (r.what === "figure") {
          const figure = make("input"), unit = make("select"), inWords = make("input");
          figure.type = "number"; figure.min = 0; figure.step = "any"; figure.value = r.figure; figure.oninput = () => { r.figure = figure.value; changed(); };
          options(unit, [["", "No unit"], ...units.map(u => [u.id, u.name])], r.unit); unit.onchange = () => { r.unit = unit.value; changed(); };
          inWords.type = "checkbox"; inWords.checked = r.inWords; inWords.onchange = () => { r.inWords = inWords.checked; changed(); };
          out.push(make("label", "field short", "Figure", figure), make("label", "field", "Unit", unit), make("label", "check", inWords, "In figures or in words"));
        } else {
          const text = make("input"); text.value = r.text; text.maxLength = 200; text.oninput = () => { r.text = text.value; changed(); };
          out.push(make("label", "field grow", "Words in the language of the reply", text));
        }
      }
      const away = button("Remove", () => { rows.splice(n, 1); paint(); (list.querySelector("select") ?? add).focus(); changed(); }, "plain"); away.setAttribute("aria-label", `Remove condition ${n + 1}`);
      const set = make("fieldset", "condition boxed", make("legend", "only-read", `Condition ${n + 1}`), make("div", "row", ...out, away));
      return set;
    }));
    if (!rows.length) list.append(make("p", "note", "It looks for nothing in what is said."));
    if (focus) list.children[focus[0]].querySelectorAll("select")[focus[1]].focus();
  };
  const add = button("Add a condition", () => { rows.push(row("must", { figure: "", words: true })); paint([rows.length - 1, 0]); changed(); });
  open(start); paint(); node.append(list, make("div", "row", add));
  return {
    node, write: body => { open(body); paint(); changed(); },
    read() {
      const body = { must: [], must_not: [] };
      for (const r of rows) {
        const side = r.way === "none" || r.way === "must_not" ? "must_not" : "must";
        body[side].push(r.way === "any" || r.way === "none" ? { any: r.lines.split("\n").map(x => x.trim()).filter(Boolean).map(x => r.known.get(x) ?? x) }
          : r.what === "words" ? r.text : { figure: r.figure === "" ? null : +r.figure, ...(r.unit ? { unit: r.unit } : {}), words: r.inWords });
      }
      return body;
    } };
}

/** The replies that the test must accept and refuse. `show()` puts beside each one what the server says of it, and offers the wrong ones that it has made */
export function examples(start, changed) {
  const node = make("div", "stack"), list = make("ol", "attempts"), more = make("div", "stack");
  let rows = start.map(x => ({ text: x.text, good: x.good })), told = [];
  const same = (a, b) => a.trim().split(/\s+/).join(" ").toLowerCase() === b.trim().split(/\s+/).join(" ").toLowerCase();
  const mark = r => {
    const x = told.find(y => y.good === r.good && same(y.text, r.text));
    r.says.replaceChildren(...(x ? [make("span", `tag ${x.right ? "good" : "bad"}`, x.passes ? "Passes" : "Fails"), make("span", "note", x.right ? x.why.join(" ") : x.good ? `It should pass. ${x.why.join(" ")}` : "It should fail.")] : []));
  };
  function paint(focus) {
    list.replaceChildren(...rows.map((r, n) => {
      const text = make("textarea"), kind = make("select"); r.says = make("div", "row"); r.says.setAttribute("aria-live", "polite");
      text.rows = r.text.length > 160 ? 4 : 2; text.value = r.text; text.maxLength = 6000; text.oninput = () => { r.text = text.value; mark(r); changed(); };
      options(kind, [["good", "Must pass"], ["bad", "Must fail"]], r.good ? "good" : "bad"); kind.onchange = () => { r.good = kind.value === "good"; mark(r); changed(); };
      const away = button("Remove", () => { rows.splice(n, 1); paint(); (list.querySelector("select") ?? good).focus(); changed(); }, "plain"); away.setAttribute("aria-label", `Remove example ${n + 1}`);
      mark(r);
      return make("li", "example", make("label", "field", `Example ${n + 1}`, kind), make("div", "stack tight", make("label", "field", "Reply", text), make("div", "row", r.says, away)));
    }));
    if (focus !== undefined) list.children[focus].querySelector("textarea").focus();
  }
  const put = (text, isGood, focus = true) => { if (rows.some(r => r.text && same(r.text, text))) return; rows.push({ text, good: isGood }); paint(focus ? rows.length - 1 : undefined); changed(); };
  const good = button("Add a good reply", () => put("", true)), bad = button("Add a bad one", () => put("", false));
  paint(); node.append(list, more, make("div", "row", good, bad));
  return {
    node, put, read: () => rows.map(({ text, good }) => ({ text, good })),
    show(all, made) {
      told = all; rows.forEach(mark);
      more.replaceChildren(...(made.length ? [make("p", "note", "Wrong replies made from the good one, with another figure or another unit:"), make("ul", "rows", ...made.map(x => make("li", "row", make("span", "said-text", x), button("Add it as a bad one", () => put(x, false, false)))))] : []));
    } };
}
