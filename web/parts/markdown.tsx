// Paints a page of the documentation: the pieces of lib/markdown.ts.
import type { ReactNode } from "react";
import type { Block, Inline } from "@/lib/markdown";
import { To } from "./to";

const inside = (all: Inline[]): ReactNode => all.map((x, n) => typeof x === "string" ? x
  : x.kind === "mark" ? <span key={n} className="mark" id={x.id} />
  : x.kind === "strong" ? <strong key={n}>{inside(x.inside)}</strong>
  : x.kind === "code" ? <code key={n}>{x.text}</code>
  : x.kind === "image" ? <img key={n} src={x.src} alt={x.alt} loading="lazy" />
  : x.to === "out" ? <a key={n} href={x.href} target="_blank" rel="noreferrer">{inside(x.inside)}</a>
  : x.to === "here" ? <a key={n} href={x.href}>{inside(x.inside)}</a>
  : <To key={n} href={x.href}>{inside(x.inside)}</To>);

function One({ x }: { x: Block }) {
  switch (x.kind) {
    case "h2": return <h2 id={x.id}>{inside(x.inside)}</h2>;
    case "h3": return <h3 id={x.id}>{inside(x.inside)}</h3>;
    case "p": return <p>{inside(x.inside)}</p>;
    case "quote": return <blockquote className="quote">{inside(x.inside)}</blockquote>;
    case "pre": return <pre>{x.text}</pre>;
    case "ul": return <ul>{x.items.map((i, n) => <li key={n}>{inside(i)}</li>)}</ul>;
    case "ol": return <ol start={x.start}>{x.items.map((i, n) => <li key={n}>{inside(i)}</li>)}</ol>;
    case "table": return <div className="table"><table>
      <thead><tr>{x.head.map((c, n) => <th key={n} scope="col">{inside(c)}</th>)}</tr></thead>
      <tbody>{x.rows.map((r, n) => <tr key={n}>{r.map((c, k) => <td key={k} data-of={x.names[k]}>{inside(c)}</td>)}</tr>)}</tbody>
    </table></div>;
  }
}
export const Markdown = ({ blocks }: { blocks: Block[] }) => blocks.map((x, n) => <One key={n} x={x} />);
