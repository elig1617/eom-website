/* Thrive at Home Institute — services library page */
(function () {
  const T = window.THRIVE;
  const list = document.getElementById("svc-list");
  const filter = document.getElementById("svc-filter");
  const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));

  function render(cat) {
    list.innerHTML = T.SERVICES.filter((s) => cat === "all" || s.category === cat).map((s) => `
      <article class="svc-detail" id="${s.id}">
        <span class="ico ${s.tone}">${s.icon}</span>
        <div>
          <h3>${esc(s.name)}</h3>
          <p>${esc(s.short)}</p>
          <div class="svc-meta">
            <div><strong>Who it's for</strong>${esc(s.who)}</div>
            <div><strong>Often covered by</strong>${esc(s.covered)}</div>
            <div><strong>Typical cost to you</strong>${esc(s.cost)}</div>
            <div><strong>Next step</strong><a href="check.html">See if you qualify &rarr;</a></div>
          </div>
        </div>
      </article>`).join("");
  }

  const cats = [["all", "All services"]].concat(Object.entries(T.CATEGORIES));
  filter.innerHTML = cats.map(([k, v]) => `<button class="chip" type="button" data-cat="${k}" aria-pressed="${k === "all"}">${esc(v)}</button>`).join("");
  filter.addEventListener("click", (e) => {
    const b = e.target.closest(".chip");
    if (!b) return;
    filter.querySelectorAll(".chip").forEach((c) => c.setAttribute("aria-pressed", String(c === b)));
    render(b.dataset.cat);
  });
  render("all");
})();
