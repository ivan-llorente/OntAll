// The one piece that the web of the staff and the customer's page share: making an element with what goes inside.
export const make = (tag, cls, ...inside) => { const e = document.createElement(tag); if (cls) e.className = cls; e.append(...inside); return e; };
