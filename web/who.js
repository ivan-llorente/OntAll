// Who you are, in the header: a button that opens two steps, first the department and then the person. The sign-in is simulated.
// Which groups there are and who is in each one is said by the server (`groups` in desk/people.py).
import { make } from "./dom.js";

const FEW = 8;        // up to so many people are shown all at once, without the first step
const RECENT = 3;     // how many of the last ones are offered above
const EVERYONE = "*all";

/** `node`: what is in the header. `chosen(id)`: somebody was picked, or nobody. Gives {fill, open}. */
export function picker(node, stored, store, chosen) {
  const [button, panel] = node.children, name = button.lastElementChild;
  let people = [], groups = [], person = null, company, looking = "";
  const key = what => `${what}-${company}`;
  const recent = () => (stored(key("recent")) || "").split(",").filter(id => people.some(p => p.id === id));
  const has = (group, id) => groups.find(g => g.id === group)?.people.some(p => p.id === id);

  function paintButton() {
    const p = people.find(x => x.id === person);
    name.textContent = button.title = p ? `${p.name}, ${p.role[0].toLowerCase()}${p.role.slice(1)}` : "Nobody yet";
  }

  function rows(some) {     // `does`: what they are in that group. Without it, all that they are
    return make("ul", "", ...some.map(({ id, does }) => {
      const p = people.find(x => x.id === id), b = make("button", "", make("b", "", p.name), " ", make("small", "", does || p.does));
      b.type = "button"; b.onclick = () => pick(id); if (id === person) b.setAttribute("aria-current", "true");
      return make("li", "", b);
    }));
  }
  const titled = (title, some) => make("section", "", make("h2", "", title), rows(some));

  function step() {     // the second one: the people of the department, and below those who work in all of them
    const group = groups.find(g => g.id === looking), every = groups.find(g => g.id === "*every");
    if (looking === EVERYONE) return [titled("Person", people)];
    if (!group) return [];
    const others = group.across || !every ? [] : every.people.filter(p => !has(looking, p.id));
    return [titled("Person", group.people), ...(others.length ? [titled("Also works in every department", others)] : [])];
  }

  function paint() {
    const small = people.length <= FEW, second = make("div", "stack"), parts = [];
    if (small) looking = EVERYONE;
    else {
      const last = recent().filter(id => id !== person).slice(0, RECENT), select = make("select");
      const option = (id, text, n) => { const o = make("option", "", n ? `${text} (${n})` : text); o.value = id; return o; };
      const some = (label, across) => { const g = make("optgroup", "", ...groups.filter(x => x.across === across).map(x => option(x.id, x.name, x.people.length))); g.label = label; return g.children.length ? [g] : []; };
      select.append(...(looking ? [] : [option("", "Choose a department")]), ...some("Departments", false), ...some("Across departments", true), option(EVERYONE, "Everyone, by name", people.length));
      select.value = looking;
      select.onchange = () => { looking = select.value; if (!select.options[0].value) select.options[0].remove(); second.replaceChildren(...step()); };
      if (last.length) parts.push(titled("Recent", last.map(id => ({ id }))));
      parts.push(make("label", "field", "Department", select));
    }
    second.replaceChildren(...step()); parts.push(second);
    if (person) { const out = make("button", "", "Sign out"); out.type = "button"; out.onclick = () => pick(null); parts.push(out); }
    panel.replaceChildren(...parts);
  }

  function open() {
    const before = stored(key("group"));     // where they were picked from, if they are still there
    looking = person ? (before === EVERYONE || has(before, person) ? before : groups.find(g => has(g.id, person))?.id || EVERYONE) : "";
    paint(); panel.hidden = false; button.setAttribute("aria-expanded", "true"); panel.scrollTop = 0;
    (panel.querySelector("select") || panel.querySelector("button"))?.focus();
  }
  function close(back) { panel.hidden = true; button.setAttribute("aria-expanded", "false"); if (back) button.focus(); }

  function pick(id) {
    if (id) { store(key("recent"), [id, ...recent().filter(x => x !== id)].slice(0, RECENT + 1).join(",")); if (has(looking, id) || looking === EVERYONE) store(key("group"), looking); }
    const same = id === person; person = id; paintButton(); close(true); if (!same) chosen(id);
  }

  button.onclick = () => panel.hidden ? open() : close();
  node.onkeydown = e => { if (e.key === "Escape" && !panel.hidden) { e.stopPropagation(); close(true); } };
  node.addEventListener("focusout", e => { if (e.relatedTarget && !node.contains(e.relatedTarget)) close(); });
  document.addEventListener("pointerdown", e => { if (!panel.hidden && !node.contains(e.target)) close(); });
  return { open, fill(all, places, now, of) { people = all; groups = places; person = now; company = of; close(); paintButton(); } };
}
