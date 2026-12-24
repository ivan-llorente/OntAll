// The Markdown of docs/ as elements. Only what those files use: ## and ###, paragraphs, lists of one level, tables, quotes, blocks of code, bold, code,
// links and pictures. docs.py refuses the rest. No text becomes HTML.
import { make } from "./dom.js";

const PART = /<!--\s*(.*?)\s*-->|\*\*(.+?)\*\*|`([^`]+)`|(!?)\[([^\]]*)\]\(([^)\s]+)\)/g;
const plain = text => text.replace(/<!--.*?-->/g, "").trim();
export const slug = text => plain(text).replace(/[`*]/g, "").toLowerCase().replace(/[^\p{L}\p{N}_\s-]/gu, "").replace(/\s/g, "-");      // like slug() of docs.py

/** `path`: which page it is, screens/inbox, to know where its links lead. `to(page, hash)`: the address of another page */
export function render(text, path, to) {
  const place = target => new URL(target, `http://docs/${path}.md`);
  function inside(text) {
    const parts = []; let from = 0;
    for (const m of text.matchAll(PART)) {
      parts.push(text.slice(from, m.index)); from = m.index + m[0].length;
      if (m[1] !== undefined) { if (/^[a-z]/.test(m[1])) { const mark = make("span", "mark"); mark.id = m[1]; parts.push(mark); } }      // a feature, to link to it. The figures (= …) are only for docs.py
      else if (m[2]) parts.push(make("strong", "", ...inside(m[2])));
      else if (m[3]) parts.push(make("code", "", m[3]));
      else if (m[4]) { const image = make("img"); image.src = `/docs${place(m[6]).pathname}`; image.alt = m[5]; image.loading = "lazy"; parts.push(image); }
      else {
        const a = make("a", "", ...inside(m[5])), at = place(m[6]);
        if (m[6].startsWith("https://")) { a.href = m[6]; a.target = "_blank"; a.rel = "noreferrer"; }
        else a.href = m[6].startsWith("#") ? m[6] : to(at.pathname.slice(1).replace(/\.md$/, ""), at.hash);
        parts.push(a);
      }
    }
    return [...parts, text.slice(from)].filter(x => x !== "");
  }
  const cells = line => line.replace(/^\||\|$/g, "").split(/(?<!\\)\|/).map(x => x.trim().replaceAll("\\|", "|"));
  const result = [], lines = text.split("\n");
  for (let i = 0; i < lines.length;) {
    const line = lines[i], take = is => { const all = []; while (i < lines.length && is(lines[i])) all.push(lines[i++]); return all; };
    const heading = line.match(/^(##|###) (.+)$/);
    if (!line.trim()) i++;
    else if (heading) { const h = make(heading[1] === "##" ? "h2" : "h3", "", ...inside(heading[2])); h.id = slug(heading[2]); result.push(h); i++; }
    else if (line.startsWith("```")) { i++; const code = take(x => !x.startsWith("```")); i++; result.push(make("pre", "", code.join("\n"))); }
    else if (line.startsWith("|")) {
      const [head, , ...rows] = take(x => x.startsWith("|")).map(cells);
      const row = (tag, all) => make("tr", "", ...all.map(x => make(tag, "", ...inside(x))));
      result.push(make("div", "table", make("table", "", make("thead", "", row("th", head)), make("tbody", "", ...rows.map(r => row("td", r))))));
    }
    else if (line.startsWith("- ")) result.push(make("ul", "", ...take(x => x.startsWith("- ")).map(x => make("li", "", ...inside(x.slice(2))))));
    else if (/^\d+\. /.test(line)) {
      const list = make("ol", "", ...take(x => /^\d+\. /.test(x)).map(x => make("li", "", ...inside(x.replace(/^\d+\. /, "")))));
      list.start = parseInt(line); result.push(list);      // the steps go on after a block of code
    }
    else if (line.startsWith("> ")) result.push(make("blockquote", "quote", ...inside(take(x => x.startsWith("> ")).map(x => x.slice(2)).join(" "))));
    else result.push(make("p", "", ...inside(take(x => x.trim() && !/^(#|```|\||- |\d+\. |> )/.test(x)).join(" "))));
  }
  return result;
}
