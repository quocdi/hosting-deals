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
    const btn = e.target && e.target.closest ? e.target.closest("[data-copy]") : null;
    if (!btn) return;
    const code = btn.getAttribute("data-copy");
    if (!code) return;
    if (navigator.clipboard && typeof navigator.clipboard.writeText === "function") {
      navigator.clipboard.writeText(code).then(() => showToast(copiedPrefix + code));
    } else {
      showToast(copiedPrefix + code);
    }
  });

  const searchInput = document.getElementById("searchInput");
  const clearSearchBtn = document.getElementById("clearSearch");
  const sortSelect = document.getElementById("sortSelect");
  const offersGrid = document.getElementById("offersGrid");
  const pills = document.querySelectorAll(".pill[data-cat]");
  const cards = document.querySelectorAll(".card[data-cat]");
  const countEl = document.getElementById("visibleCount");
  const noResults = document.getElementById("noResults");
  const resetButton = document.getElementById("resetFilters");
  const prefix = countEl ? (countEl.getAttribute("data-prefix") || "") : "";
  const suffix = countEl ? (countEl.getAttribute("data-suffix") || "") : "";
  const suffixSingular = countEl ? (countEl.getAttribute("data-suffix-singular") || suffix) : "";
  let activeCat = "all";

  function applySort() {
    if (!sortSelect || !offersGrid || typeof offersGrid.appendChild !== "function") return;
    const mode = sortSelect.value || "latest";
    const sorted = Array.from(cards).sort((a, b) => {
      if (mode === "provider") {
        const pa = (a.getAttribute("data-provider") || "").toLowerCase();
        const pb = (b.getAttribute("data-provider") || "").toLowerCase();
        return pa.localeCompare(pb);
      }
      const da = a.getAttribute("data-updated") || "";
      const db = b.getAttribute("data-updated") || "";
      return db.localeCompare(da);
    });
    sorted.forEach((card) => offersGrid.appendChild(card));
  }

  function applyFilter() {
    const q = (searchInput ? searchInput.value : "").trim().toLowerCase();
    if (clearSearchBtn) clearSearchBtn.hidden = !q;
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
    if (countEl) {
      const unit = shown === 1 ? suffixSingular : suffix;
      countEl.textContent = (prefix + " " + shown + " " + unit).trim();
    }
    if (noResults) noResults.hidden = cards.length === 0 || shown !== 0;
  }

  pills.forEach((p) => {
    p.addEventListener("click", () => {
      pills.forEach((x) => {
        x.classList.remove("active");
        x.setAttribute("aria-pressed", "false");
      });
      p.classList.add("active");
      p.setAttribute("aria-pressed", "true");
      activeCat = p.getAttribute("data-cat") || "all";
      applyFilter();
    });
  });

  if (searchInput) {
    searchInput.addEventListener("input", applyFilter);
    searchInput.addEventListener("keydown", (e) => {
      if (e && e.key === "Escape" && searchInput.value) {
        searchInput.value = "";
        applyFilter();
      }
    });
  }
  if (clearSearchBtn) {
    clearSearchBtn.addEventListener("click", () => {
      if (searchInput) {
        searchInput.value = "";
        searchInput.focus();
      }
      applyFilter();
    });
  }
  if (sortSelect) {
    sortSelect.addEventListener("change", () => {
      applySort();
      applyFilter();
    });
  }
  if (resetButton) resetButton.addEventListener("click", () => {
    if (searchInput) searchInput.value = "";
    activeCat = "all";
    pills.forEach((p) => {
      const selected = p.getAttribute("data-cat") === "all";
      p.classList.toggle("active", selected);
      p.setAttribute("aria-pressed", String(selected));
    });
    applyFilter();
    if (searchInput) searchInput.focus();
  });
  applyFilter();
})();