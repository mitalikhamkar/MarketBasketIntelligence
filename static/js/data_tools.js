function addControls(table, label, step, total, render) {
  let shown = Math.min(step, total);
  const draws = [];
  const redraw = () => { render(shown); draws.forEach(draw => draw()); };
  const makeBar = () => {
    const bar = document.createElement("p"), count = document.createElement("span");
    const buttons = [["Show more", () => shown + step], ["Show all", () => total],
      ["Show less", () => step]].map(([text, next]) => {
      const button = document.createElement("button");
      button.type = "button"; button.className = "button button-secondary";
      button.textContent = `${text} ${label}`;
      button.onclick = () => {
        shown = Math.min(next(), total); redraw();
        if (text === "Show less") table.closest("section").scrollIntoView();
      };
      bar.append(button, " ");
      return button;
    });
    bar.append(count);
    draws.push(() => {
      buttons[0].hidden = buttons[1].hidden = shown >= total;
      buttons[2].hidden = shown <= Math.min(step, total);
      count.textContent = ` Showing ${shown} of ${total} ${label}`;
    });
    return bar;
  };
  table.before(makeBar()); table.after(makeBar());  // same controls above and below
  redraw();
}

function paginate(root) {
  root.querySelectorAll("table[data-page]").forEach(table => {
    const rows = [...table.rows].slice(1);
    addControls(table, "rows", Number(table.dataset.page), rows.length,
      shown => rows.forEach((row, i) => row.hidden = i >= shown));
    if (table.dataset.cols)  // the first column (transaction ID) always stays
      addControls(table, "products", Number(table.dataset.cols), table.rows[0].cells.length - 1,
        shown => [...table.rows].forEach(row =>
          [...row.cells].forEach((cell, i) => cell.hidden = i > shown)));
  });
}
paginate(document);

const form = document.getElementById("classify-form");
if (form) form.addEventListener("submit", async event => {
  event.preventDefault();  // stops the full page reload
  const results = document.getElementById("results"), button = form.querySelector("button");
  const query = new URLSearchParams(new FormData(form));
  query.set("run", "1");
  button.disabled = true;
  results.innerHTML = '<p class="panel notice">Working…</p>';
  try {
    const response = await fetch("?" + query);
    if (!response.ok) throw new Error(`Server error ${response.status}. Is the dataset still there?`);
    const page = new DOMParser().parseFromString(await response.text(), "text/html");
    const error = page.querySelector(".notice.error"), fresh = page.getElementById("results");
    if (!error && !fresh) throw new Error("Unexpected reply from the server.");
    results.replaceChildren(...(error ? [error] : fresh.childNodes));
    history.replaceState(null, "", "?" + query);
  } catch (problem) {
    results.innerHTML = '<p class="panel notice error"></p>';
    results.firstChild.textContent = problem.message;
  } finally { button.disabled = false; }
});