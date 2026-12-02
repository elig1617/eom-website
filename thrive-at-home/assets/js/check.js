/* Thrive at Home Institute — benefits checker wizard */
(function () {
  const T = window.THRIVE;
  const steps = Array.from(document.querySelectorAll(".wstep"));
  const bars = Array.from(document.querySelectorAll(".progress span"));
  const nextBtn = document.getElementById("next-btn");
  const backBtn = document.getElementById("back-btn");
  const nav = document.getElementById("wizard-nav");
  const err = document.getElementById("wizard-error");
  const results = document.getElementById("results");
  const codesInput = document.getElementById("codes");
  const codeMatch = document.getElementById("code-match");
  let current = 0;

  const val = (name) => (document.querySelector(`input[name="${name}"]:checked`) || {}).value || "";
  const vals = (name) => Array.from(document.querySelectorAll(`.wstep input[name="${name}"]:checked`)).map((i) => i.value).filter((v) => v !== "none");

  // "None" / "not sure" options are exclusive of the others in their group
  ["conditions", "needs"].forEach((group) => {
    document.querySelectorAll(`.wstep input[name="${group}"]`).forEach((box) => {
      box.addEventListener("change", () => {
        if (!box.checked) return;
        document.querySelectorAll(`.wstep input[name="${group}"]`).forEach((o) => {
          if (o !== box && (box.value === "none" || o.value === "none")) o.checked = false;
        });
      });
    });
  });

  function validate(i) {
    if (i === 0 && (!val("who") || !val("age"))) return "Please answer both questions to continue.";
    if (i === 1 && !document.querySelector('.wstep input[name="coverage"]:checked')) return "Please choose at least one option. \"I'm not sure\" is fine.";
    if (i === 2 && !document.querySelector('.wstep input[name="conditions"]:checked') && !codesInput.value.trim()) return "Please choose at least one option, or \"None of these.\"";
    if (i === 3 && !document.querySelector('.wstep input[name="needs"]:checked')) return "Please choose at least one option, or \"Nothing right now.\"";
    return "";
  }

  function show(i, initial) {
    steps.forEach((s, n) => s.classList.toggle("hidden", n !== i));
    bars.forEach((b, n) => { b.className = n < i ? "done" : n === i ? "current" : ""; });
    backBtn.style.visibility = i === 0 ? "hidden" : "visible";
    nextBtn.innerHTML = i === steps.length - 1 ? "See my results &rarr;" : "Continue &rarr;";
    err.classList.add("hidden");
    current = i;
    if (initial) return;
    const h = steps[i].querySelector("h2");
    if (h) { h.setAttribute("tabindex", "-1"); h.focus({ preventScroll: true }); }
    document.getElementById("wizard").scrollIntoView({ behavior: "smooth", block: "start" });
  }

  function answers() {
    const a = { who: val("who"), age: val("age"), coverage: vals("coverage"), conditions: vals("conditions"), needs: vals("needs") };
    T.codesToConditions(codesInput.value).forEach((m) => {
      if (m.cond === "mobility_hint") { if (!a.needs.includes("mobility")) a.needs.push("mobility"); }
      else if (m.cond && !a.conditions.includes(m.cond)) a.conditions.push(m.cond);
    });
    return a;
  }

  codesInput.addEventListener("input", () => {
    const found = T.codesToConditions(codesInput.value).filter((m) => m.code.length >= 3);
    if (!found.length) { codeMatch.textContent = ""; return; }
    codeMatch.innerHTML = found.map((m) => m.label ? `✓ ${m.code}: ${m.label}` : `${m.code}: we'll review this with you`).join("<br>");
  });

  function esc(s) { return String(s).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c])); }

  function renderResults() {
    const a = answers();
    const list = T.evaluate(a);
    document.getElementById("results-count").textContent = `${list.length} service${list.length === 1 ? "" : "s"} matched`;
    document.getElementById("results-list").innerHTML = list.map((r) => `
      <article class="result${r.priority ? " priority" : ""}">
        <span class="ico ${r.service.tone}">${r.service.icon}</span>
        <div>
          <h3>${esc(r.service.name)}${r.priority ? '<span class="badge">Top match</span>' : ""}</h3>
          <p>${esc(r.service.short)}</p>
          <p class="why">Why you may qualify: ${esc(r.why)}</p>
        </div>
      </article>`).join("");

    // Fill hidden form fields
    const f = document.forms.eligibility;
    f.who.value = a.who; f.age.value = a.age;
    f.coverage.value = a.coverage.join(", ");
    f.conditions.value = a.conditions.join(", ");
    f.needs.value = a.needs.join(", ");
    f.codes.value = codesInput.value.trim();
    f.matched_services.value = list.map((r) => r.service.name).join("; ");
    document.getElementById("patient-name-wrap").classList.toggle("hidden", a.who !== "loved");

    steps.forEach((s) => s.classList.add("hidden"));
    nav.classList.add("hidden");
    bars.forEach((b) => (b.className = "done"));
    results.classList.remove("hidden");
    results.focus({ preventScroll: true });
    document.getElementById("wizard").scrollIntoView({ behavior: "smooth", block: "start" });
  }

  nextBtn.addEventListener("click", () => {
    const msg = validate(current);
    if (msg) { err.textContent = msg; err.classList.remove("hidden"); return; }
    if (current < steps.length - 1) show(current + 1); else renderResults();
  });
  backBtn.addEventListener("click", () => current > 0 && show(current - 1));
  document.getElementById("restart").addEventListener("click", (e) => {
    e.preventDefault();
    document.querySelectorAll(".wstep input").forEach((i) => { if (i.type === "text") i.value = ""; else i.checked = false; });
    codeMatch.textContent = "";
    results.classList.add("hidden");
    nav.classList.remove("hidden");
    show(0);
  });

  show(0, true);
})();
