/* Thrive at Home Institute — shared site behavior */

/* ====== EDIT THESE BEFORE LAUNCH ====== */
window.THRIVE_CONFIG = {
  phoneDisplay: "(888) 555-0199",   // TODO: replace with your real toll-free number
  phoneHref: "+18885550199",
  hours: "Mon–Fri 8am–8pm · Sat 9am–2pm",
  email: "help@thriveathome.org",     // TODO: replace with your real address/domain
};
/* ====================================== */

(function () {
  const C = window.THRIVE_CONFIG;

  // Fill phone / hours / email placeholders
  document.querySelectorAll("[data-phone]").forEach((el) => {
    el.textContent = C.phoneDisplay;
    if (el.tagName === "A") el.href = "tel:" + C.phoneHref;
  });
  document.querySelectorAll("[data-phone-link]").forEach((el) => (el.href = "tel:" + C.phoneHref));
  document.querySelectorAll("[data-hours]").forEach((el) => (el.textContent = C.hours));
  document.querySelectorAll("[data-email]").forEach((el) => {
    el.textContent = C.email;
    if (el.tagName === "A") el.href = "mailto:" + C.email;
  });
  document.querySelectorAll("[data-year]").forEach((el) => (el.textContent = new Date().getFullYear()));

  // Mobile menu
  const toggle = document.querySelector(".menu-toggle");
  const nav = document.querySelector(".nav");
  if (toggle && nav) {
    toggle.addEventListener("click", () => {
      const open = nav.classList.toggle("open");
      toggle.setAttribute("aria-expanded", String(open));
    });
  }

  // AJAX submit for Netlify-style forms (works on Netlify; shows friendly fallback elsewhere)
  window.thriveSubmit = async function (form) {
    const data = new URLSearchParams(new FormData(form)).toString();
    try {
      const res = await fetch("/", {
        method: "POST",
        headers: { "Content-Type": "application/x-www-form-urlencoded" },
        body: data,
      });
      return res.ok;
    } catch (e) {
      return false;
    }
  };

  document.querySelectorAll("form[data-ajax]").forEach((form) => {
    form.addEventListener("submit", async (e) => {
      e.preventDefault();
      if (!form.reportValidity()) return;
      const btn = form.querySelector("button[type=submit]");
      if (btn) { btn.disabled = true; btn.textContent = "Sending…"; }
      const ok = await window.thriveSubmit(form);
      const success = document.getElementById(form.dataset.success);
      form.classList.add("hidden");
      if (success) {
        success.classList.remove("hidden");
        const note = success.querySelector("[data-fallback]");
        if (note && !ok) note.classList.remove("hidden");
        success.focus();
      }
    });
  });
})();
