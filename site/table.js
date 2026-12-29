// Search and sorting of a table of places. Without JavaScript the table shows every row.
// The form has the words for one, few and many rows, and how many rows to show at first.
const form = document.getElementById("hladanie");
const [one, few, many] = form.dataset.words.split("|");
const shown = Number(form.dataset.shown ?? Infinity);
const body = document.getElementById("zoznam");
const more = document.getElementById("viac");
const count = document.getElementById("pocet");
const fold = (text) => text.normalize("NFKD").replace(/\p{M}/gu, "").toLowerCase().trim();
const value = (cell) => Number(cell.dataset.v ?? cell.textContent.replace(/\D/g, ""));
const rows = [...body.rows].map((row) => ({
  row, name: row.dataset.name ?? row.cells[0].textContent, text: fold(row.cells[0].textContent), values: [...row.cells].map(value),
}));
const names = new Intl.Collator("sk");
let all = false;

function show() {
  const query = fold(form.elements.q.value);
  const column = Number(form.elements.zoradit.value);
  const found = rows
    .filter((r) => r.text.includes(query))
    .sort((a, b) => (column ? b.values[column] - a.values[column] : 0) || names.compare(a.name, b.name));
  body.replaceChildren(...(all ? found : found.slice(0, shown)).map((r) => r.row));
  if (more) more.hidden = all || found.length <= shown;
  const n = found.length;
  count.textContent = n ? `${n} ${n === 1 ? one : n < 5 ? few : many}` : form.dataset.none;
}

form.addEventListener("input", () => { all = false; show(); });
form.addEventListener("submit", (event) => event.preventDefault());
more?.addEventListener("click", () => { all = true; show(); });
show();
