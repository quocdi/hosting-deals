(function () {
  const toast = document.getElementById("toast");
  const copiedPrefix = document.body.getAttribute("data-copied-prefix") || "Copied: ";
  function showToast(msg) {
    if (!toast) return;
    toast.textContent = msg;
    toast.classList.add("show");
    setTimeout(() => toast.classList.remove("show"), 2200);
  }

  document.addEventListener("click", function (e) {
    const btn = e.target.closest("[data-copy]");
    if (!btn) return;
    const code = btn.getAttribute("data-copy");
    if (!code) return;
    if (navigator.clipboard) {
      navigator.clipboard.writeText(code).then(() => showToast(copiedPrefix + code));
    } else {
      showToast(copiedPrefix + code);
    }
  });

  const searchInput = document.getElementById("searchInput");
  const pills = document.querySelectorAll(".pill[data-cat]");
  const cards = document.querySelectorAll(".card[data-cat]");
  const countEl = document.getElementById("visibleCount");
  const prefix = countEl ? (countEl.getAttribute("data-prefix") || "") : "";
  const suffix = countEl ? (countEl.getAttribute("data-suffix") || "") : "";
  let activeCat = "all";

  function applyFilter() {
    const q = (searchInput ? searchInput.value : "").trim().toLowerCase();
    let shown = 0;
    cards.forEach((card) => {
      const cat = card.getAttribute("data-cat") || "";
      const hay = (card.getAttribute("data-search") || "").toLowerCase();
      const matchCat = activeCat === "all" || cat === activeCat;
      const matchQ = !q || hay.includes(q);
      const visible = matchCat && matchQ;
      card.style.display = visible ? "flex" : "none";
      if (visible) shown++;
    });
    if (countEl) countEl.textContent = (prefix + " " + shown + " " + suffix).trim();
  }

  pills.forEach((p) => {
    p.addEventListener("click", () => {
      pills.forEach((x) => x.classList.remove("active"));
      p.classList.add("active");
      activeCat = p.getAttribute("data-cat") || "all";
      applyFilter();
    });
  });

  if (searchInput) searchInput.addEventListener("input", applyFilter);
})();