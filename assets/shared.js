/* Shared: TOC active-on-scroll for pages that have .toc a[href^="#"] */
(function () {
  const tocLinks = document.querySelectorAll('.toc a[href^="#"]');
  if (!tocLinks.length) return;

  const ids = Array.from(tocLinks)
    .map((a) => a.getAttribute('href').slice(1))
    .filter(Boolean);
  const sections = ids.map((id) => document.getElementById(id)).filter(Boolean);
  if (!sections.length) return;

  function update() {
    let current = sections[0].id;
    const yLine = 160;
    for (const s of sections) {
      const t = s.getBoundingClientRect().top;
      if (t < yLine) current = s.id;
    }
    tocLinks.forEach((a) => {
      a.classList.toggle('active', a.getAttribute('href') === '#' + current);
    });
  }
  update();
  window.addEventListener('scroll', update, { passive: true });
})();
