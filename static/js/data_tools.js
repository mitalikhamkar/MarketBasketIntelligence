function paginate(root) {
  root.querySelectorAll("table[data-page]").forEach(table => {
    const step = Number(table.dataset.page), rows = [...table.rows].slice(1);
    let shown = step;
    const bar = document.createElement("p"), count = document.createElement("span");
    const draw = () => {
      rows.forEach((row, i) => row.hidden = i >= shown);
      count.textContent = ` Showing ${Math.min(shown, rows.length)} of ${rows.length} rows`;
    };
    [["Show more", () => shown += step], ["Show less", () => shown = step],
     ["Show all", () => shown = rows.length]].forEach(([text, action]) => {
      const button = document.createElement("button");
      button.type = "button"; button.className = "button button-secondary"; button.textContent = text;
      button.onclick = () => { action(); draw(); };
      bar.append(button, " ");
    });
    bar.append(count); table.before(bar); draw();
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