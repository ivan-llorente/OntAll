// The Markdown of docs/ in pieces, that parts/markdown.tsx paints. Only what those files use: ## and ###, paragraphs, lists of one level, tables, quotes,
// blocks of code, bold, code, links and pictures. docs.py refuses the rest. No text becomes HTML.
export type Inline = string | { kind: "mark"; id: string } | { kind: "strong"; inside: Inline[] } | { kind: "code"; text: string } | { kind: "image"; src: string; alt: string }
  | { kind: "link"; inside: Inline[]; href: string; to: "out" | "here" | "page" };
export type Block = { kind: "h2" | "h3"; id: string; inside: Inline[] } | { kind: "p" | "quote"; inside: Inline[] } | { kind: "pre"; text: string }
  | { kind: "ul"; items: Inline[][] } | { kind: "ol"; start: number; items: Inline[][] } | { kind: "table"; head: Inline[][]; names: string[]; rows: Inline[][][] };

const PART = /<!--\s*(.*?)\s*-->|\*\*(.+?)\*\*|`([^`]+)`|(!?)\[([^\]]*)\]\(([^)\s]+)\)/g;
const plain = (text: string) => text.replace(/<!--.*?-->/g, "").replace(/[`*]/g, "").trim();
export const slug = (text: string) => plain(text).toLowerCase().replace(/[^\p{L}\p{N}_\s-]/gu, "").replace(/\s/g, "-");      // like slug() of docs.py

/** `path`: which page it is, screens/inbox, to know where its links lead. `to`: the address of another page */
export function parse(text: string, path: string, to: (page: string) => string): Block[] {
  const place = (target: string) => new URL(target, `http://docs/${path}.md`);
  function inside(text: string): Inline[] {
    const parts: Inline[] = []; let from = 0;
    for (const m of text.matchAll(PART)) {
      parts.push(text.slice(from, m.index)); from = m.index + m[0].length;
      if (m[1] !== undefined) { if (/^[a-z]/.test(m[1])) parts.push({ kind: "mark", id: m[1] }); }      // a feature, to link to it. The figures (= …) are only for docs.py
      else if (m[2]) parts.push({ kind: "strong", inside: inside(m[2]) });
      else if (m[3]) parts.push({ kind: "code", text: m[3] });
      else if (m[4]) parts.push({ kind: "image", src: `/docs${place(m[6]).pathname}`, alt: m[5] });
      else {
        const at = place(m[6]), out = m[6].startsWith("https://"), here = m[6].startsWith("#");
        parts.push({ kind: "link", inside: inside(m[5]), to: out ? "out" : here ? "here" : "page", href: out || here ? m[6] : to(at.pathname.slice(1).replace(/\.md$/, "")) + at.hash });
      }
    }
    return [...parts, text.slice(from)].filter(x => x !== "");
  }
  const cells = (line: string) => line.replace(/^\||\|$/g, "").split(/(?<!\\)\|/).map(x => x.trim().replaceAll("\\|", "|"));
  const result: Block[] = [], lines = text.split("\n");
  for (let i = 0; i < lines.length;) {
    const line = lines[i], take = (is: (x: string) => boolean) => { const all: string[] = []; while (i < lines.length && is(lines[i])) all.push(lines[i++]); return all; };
    const heading = line.match(/^(##|###) (.+)$/);
    if (!line.trim()) i++;
    else if (heading) { result.push({ kind: heading[1] === "##" ? "h2" : "h3", id: slug(heading[2]), inside: inside(heading[2]) }); i++; }
    else if (line.startsWith("```")) { i++; const code = take(x => !x.startsWith("```")); i++; result.push({ kind: "pre", text: code.join("\n") }); }
    else if (line.startsWith("|")) {
      const [head, , ...rows] = take(x => x.startsWith("|")).map(cells);
      result.push({ kind: "table", head: head.map(inside), names: head.map(plain), rows: rows.map(r => r.map(inside)) });
    }
    else if (line.startsWith("- ")) result.push({ kind: "ul", items: take(x => x.startsWith("- ")).map(x => inside(x.slice(2))) });
    else if (/^\d+\. /.test(line)) result.push({ kind: "ol", start: parseInt(line), items: take(x => /^\d+\. /.test(x)).map(x => inside(x.replace(/^\d+\. /, ""))) });      // the steps go on after a block of code
    else if (line.startsWith("> ")) result.push({ kind: "quote", inside: inside(take(x => x.startsWith("> ")).map(x => x.slice(2)).join(" ")) });
    else { const first = lines[i++]; result.push({ kind: "p", inside: inside([first, ...take(x => !!x.trim() && !/^(#|```|\||- |\d+\. |> )/.test(x))].join(" ")) }); }      // it always goes on, also with a line that it does not know
  }
  return result;
}
