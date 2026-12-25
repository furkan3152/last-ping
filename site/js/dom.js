// One element of the page with its properties and what stands in it.
export const node = (tag, props = {}, ...children) => { const e = Object.assign(document.createElement(tag), props); e.append(...children); return e; };

// A cell with a number. On a phone a table has no head, and there the name stands before the number.
export const cell = (name, ...what) => { const td = node("td", { className: "n" }, ...what); td.dataset.name = name; return td; };
