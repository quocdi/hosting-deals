from __future__ import annotations

import html
import json
from dataclasses import replace
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional

from .config import Settings
from .evergreen import TABLE_UI, TOP_5_PICKS, build_evergreen_guides, format_month_year
from .i18n import get_ui
from .info_pages import CONTACT_URL, INFO_PAGE_SLUGS, INFO_UPDATED_AT, InfoPage, get_info_pages
from .models import Provider, PublishedArticle
from .safety import affiliate_ready, json_script, outbound_url, parse_date, safe_color, safe_url, sanitize_html

REVIEW_UI = {
    "en": {
        "checked_offer": "Offer details checked", "checked_at": "Last checked", "ends_at": "Offer ends",
        "checked_terms_notice": "Price and listed terms were checked at the time shown. Confirm availability, the final charge and renewal price with the provider.",
        "empty_offers": "No current offers are available. Check back for updates.",
    },
    "vi": {
        "checked_offer": "Đã đối chiếu thông tin gói", "checked_at": "Đối chiếu gần nhất", "ends_at": "Ưu đãi kết thúc",
        "checked_terms_notice": "Giá và điều kiện được đối chiếu vào thời điểm hiển thị. Xem tình trạng gói, tổng tiền thanh toán và giá gia hạn tại nhà cung cấp.",
        "empty_offers": "Chưa có ưu đãi hiện hành. Hãy quay lại sau để xem cập nhật.",
    },
    "es": {
        "checked_offer": "Condiciones de la oferta comprobadas", "checked_at": "Última comprobación", "ends_at": "Fin de la oferta",
        "checked_terms_notice": "El precio y las condiciones se comprobaron en la fecha indicada. Confirma la disponibilidad, el importe final y la renovación con el proveedor.",
        "empty_offers": "No hay ofertas vigentes disponibles. Vuelve más tarde para ver las novedades.",
    },
    "de": {
        "checked_offer": "Angebotsdetails geprüft", "checked_at": "Zuletzt geprüft", "ends_at": "Angebotsende",
        "checked_terms_notice": "Preis und Bedingungen wurden zum angegebenen Zeitpunkt geprüft. Bestätige Verfügbarkeit, Gesamtbetrag und Verlängerungspreis beim Anbieter.",
        "empty_offers": "Derzeit sind keine aktuellen Angebote verfügbar. Schau später wieder vorbei.",
    },
    "ja": {
        "checked_offer": "プランの条件を確認済み", "checked_at": "最終確認", "ends_at": "特典の終了日時",
        "checked_terms_notice": "表示日時に価格と掲載条件を確認しました。提供元で利用可否、支払総額、更新料金をご確認ください。",
        "empty_offers": "現在掲載できる特典はありません。後ほど最新情報をご確認ください。",
    },
}

STYLE_CSS = """
[hidden] { display: none !important; }
.source-note { background:#eff6ff; border:1px solid #bfdbfe; border-radius:10px; padding:12px; margin:12px 0; font-size:.88rem; }
.source-note p { margin:6px 0 0; color:#475569; }
.affiliate-notice { color:#475569; font-size:.84rem; margin:10px 0; }
.affiliate-notice a { text-decoration:underline; }
.footer-links { display:flex; flex-wrap:wrap; gap:8px 22px; margin:12px 0; }
.container.info-wrap { max-width:900px; padding-top:32px; padding-bottom:32px; }
.info-wrap .article-main { width:100%; }
.info-updated { color:#475569; font-size:.88rem; margin:12px 0; }
.no-results { padding:24px; margin:12px 0 28px; text-align:center; border:1px solid #e2e8f0; border-radius:14px; background:#fff; }
.no-results p { margin-bottom:14px; }
:root {
  --bg: #f8fafc;
  --surface: #ffffff;
  --text: #0f172a;
  --muted: #475569;
  --border: #e2e8f0;
  --primary: #2563eb;
  --primary-dark: #1d4ed8;
  --accent: #f97316;
  --success: #16a34a;
  --radius: 14px;
  --shadow: 0 4px 20px rgba(15, 23, 42, 0.06);
}
* { box-sizing: border-box; margin: 0; padding: 0; }
body {
  font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Inter, "Noto Sans JP", sans-serif;
  background: var(--bg);
  color: var(--text);
  line-height: 1.65;
}
a { color: var(--primary); text-decoration: none; }
a:hover { text-decoration: underline; }
.container { max-width: 1140px; margin: 0 auto; padding: 0 20px; }

.topbar {
  background: var(--surface);
  border-bottom: 1px solid var(--border);
  position: sticky;
  top: 0;
  z-index: 30;
}
.topbar-inner {
  display: flex;
  align-items: center;
  justify-content: space-between;
  min-height: 64px;
  gap: 14px;
  flex-wrap: wrap;
  padding: 8px 0;
}
.brand {
  font-size: 1.1rem;
  font-weight: 800;
  color: var(--text);
  display: flex;
  align-items: center;
  gap: 8px;
}
.brand:hover { text-decoration: none; }
.nav-right { display: flex; align-items: center; gap: 14px; flex-wrap: wrap; }
.nav-links { display: flex; gap: 14px; font-size: 0.92rem; font-weight: 600; }
.nav-links a { color: var(--muted); }
.nav-links a:hover { color: var(--primary); text-decoration: none; }

.lang-switcher {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  background: #f1f5f9;
  border: 1px solid var(--border);
  border-radius: 999px;
  padding: 3px;
}
.lang-pill {
  font-size: 0.78rem;
  font-weight: 700;
  color: var(--muted);
  padding: 4px 9px;
  border-radius: 999px;
  transition: all 0.15s ease;
}
.lang-pill:hover { color: var(--text); text-decoration: none; background: #e2e8f0; }
.lang-pill.active { background: var(--primary); color: #fff; }

.hero {
  background: linear-gradient(135deg, #0f172a 0%, #1e3a8a 52%, #2563eb 100%);
  color: #fff;
  padding: 48px 0 44px;
  margin-bottom: 30px;
}
.hero h1 { font-size: clamp(1.6rem, 3vw, 2.35rem); line-height: 1.25; margin-bottom: 12px; }
.hero p { color: #dbeafe; max-width: 700px; font-size: 1.02rem; margin-bottom: 22px; }
.search-bar {
  display: flex;
  max-width: 580px;
  background: #fff;
  border-radius: 12px;
  padding: 6px;
  box-shadow: 0 10px 30px rgba(0,0,0,0.2);
}
.search-bar input {
  flex: 1;
  border: none;
  outline: none;
  padding: 10px 14px;
  font-size: 0.96rem;
  color: var(--text);
}
.search-bar span {
  display: inline-flex;
  align-items: center;
  padding: 0 14px;
  color: var(--muted);
  font-weight: 600;
  font-size: 0.88rem;
}

.filters {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
  margin-bottom: 24px;
  align-items: center;
  justify-content: space-between;
}
.pill-group { display: flex; flex-wrap: wrap; gap: 8px; }
.pill {
  border: 1px solid var(--border);
  background: var(--surface);
  color: var(--muted);
  padding: 8px 16px;
  border-radius: 999px;
  font-weight: 600;
  font-size: 0.9rem;
  cursor: pointer;
  transition: all 0.15s ease;
}
.pill:hover, .pill.active { background: var(--primary); color: #fff; border-color: var(--primary); }
.count-note { color: var(--muted); font-size: 0.9rem; }

.grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(320px, 1fr));
  gap: 22px;
  margin-bottom: 48px;
}
.card {
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: var(--radius);
  padding: 22px;
  box-shadow: var(--shadow);
  display: flex;
  flex-direction: column;
  gap: 12px;
  transition: transform 0.15s ease, box-shadow 0.15s ease;
}
.card:hover { transform: translateY(-3px); box-shadow: 0 10px 28px rgba(15, 23, 42, 0.1); }
.card-meta { display: flex; align-items: center; justify-content: space-between; gap: 8px; flex-wrap: wrap; }
.provider-badge {
  color: #fff;
  font-size: 0.78rem;
  font-weight: 700;
  padding: 4px 10px;
  border-radius: 999px;
}
.region-badge {
  background: #f1f5f9;
  color: #334155;
  font-size: 0.74rem;
  font-weight: 600;
  padding: 3px 8px;
  border-radius: 999px;
}
.discount-badge {
  background: #fff7ed;
  color: #c2410c;
  border: 1px solid #fed7aa;
  font-size: 0.78rem;
  font-weight: 700;
  padding: 3px 10px;
  border-radius: 999px;
}
.card h2 { font-size: 1.1rem; line-height: 1.38; }
.card h2 a { color: var(--text); }
.card h2 a:hover { color: var(--primary); text-decoration: none; }
.card-excerpt { color: var(--muted); font-size: 0.92rem; flex: 1; }
.card-date { font-size: 0.82rem; color: #64748b; }

.coupon-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  background: #f1f5f9;
  border: 1.5px dashed #94a3b8;
  border-radius: 10px;
  padding: 8px 12px;
  gap: 8px;
}
.coupon-code { font-family: ui-monospace, Consolas, monospace; font-weight: 800; font-size: 0.92rem; letter-spacing: 0.4px; color: var(--text); }
.btn-copy {
  background: var(--text);
  color: #fff;
  border: none;
  border-radius: 8px;
  padding: 6px 12px;
  font-size: 0.8rem;
  font-weight: 700;
  cursor: pointer;
}
.btn-copy:hover { opacity: 0.88; }

.card-actions { display: flex; gap: 10px; margin-top: 4px; }
.btn-primary {
  flex: 1;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  background: var(--primary);
  color: #fff;
  padding: 10px 14px;
  border-radius: 10px;
  font-weight: 700;
  font-size: 0.92rem;
  text-align: center;
}
.btn-primary:hover { background: var(--primary-dark); text-decoration: none; }
.btn-secondary {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  border: 1px solid var(--border);
  background: var(--surface);
  color: var(--text);
  padding: 10px 14px;
  border-radius: 10px;
  font-weight: 600;
  font-size: 0.9rem;
}
.btn-secondary:hover { background: #f1f5f9; text-decoration: none; }

.article-wrap {
  display: grid;
  grid-template-columns: minmax(0, 1fr) 320px;
  gap: 28px;
  margin: 28px auto 56px;
  align-items: start;
}
@media (max-width: 860px) { .article-wrap { grid-template-columns: 1fr; } }
.article-main {
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: var(--radius);
  padding: 32px;
  box-shadow: var(--shadow);
}
.breadcrumbs { font-size: 0.86rem; color: var(--muted); margin-bottom: 14px; }
.article-main h1 { font-size: clamp(1.45rem, 2.8vw, 2.02rem); line-height: 1.3; margin: 12px 0 14px; }
.article-body h2 { font-size: 1.28rem; margin: 24px 0 10px; color: #0f172a; }
.article-body h3 { font-size: 1.08rem; margin: 18px 0 8px; }
.article-body p { margin-bottom: 14px; color: #1e293b; }
.article-body ul, .article-body ol { margin: 0 0 16px 22px; }
.article-body li { margin-bottom: 8px; }

.cta-box {
  background: linear-gradient(135deg, #eff6ff 0%, #fff7ed 100%);
  border: 1.5px solid #bfdbfe;
  border-radius: var(--radius);
  padding: 22px;
  margin: 22px 0;
}
.cta-box h3 { margin-bottom: 8px; font-size: 1.08rem; }
.sidebar-card {
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: var(--radius);
  padding: 22px;
  box-shadow: var(--shadow);
  position: sticky;
  top: 84px;
  display: flex;
  flex-direction: column;
  gap: 14px;
}
.highlight-list { list-style: none; display: flex; flex-direction: column; gap: 8px; font-size: 0.92rem; }
.highlight-list li::before { content: "✓ "; color: var(--success); font-weight: 800; }
.related-list { list-style: none; display: flex; flex-direction: column; gap: 10px; margin-top: 8px; }
.related-list a { font-size: 0.9rem; font-weight: 600; color: var(--text); }
.related-list a:hover { color: var(--primary); }

footer {
  background: var(--surface);
  border-top: 1px solid var(--border);
  padding: 28px 0;
  color: var(--muted);
  font-size: 0.88rem;
}
.toast {
  position: fixed;
  bottom: 24px;
  right: 24px;
  background: #0f172a;
  color: #fff;
  padding: 12px 18px;
  border-radius: 10px;
  font-weight: 600;
  font-size: 0.9rem;
  opacity: 0;
  transform: translateY(12px);
  transition: all 0.2s ease;
  pointer-events: none;
  z-index: 99;
}
.toast.show { opacity: 1; transform: translateY(0); }

/* Top 5 Comparison Table & Evergreen Guides */
.top5-section {
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: var(--radius);
  padding: 24px;
  box-shadow: var(--shadow);
  margin-bottom: 28px;
}
.top5-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 12px;
  flex-wrap: wrap;
  margin-bottom: 16px;
}
.top5-head h2 { font-size: 1.32rem; line-height: 1.3; margin-bottom: 4px; }
.top5-head p { color: var(--muted); font-size: 0.93rem; }
.verified-pill {
  background: #dcfce7;
  color: #15803d;
  border: 1px solid #86efac;
  font-size: 0.8rem;
  font-weight: 700;
  padding: 5px 12px;
  border-radius: 999px;
  white-space: nowrap;
}
.table-scroll { width: 100%; overflow-x: auto; }
.cmp-table {
  width: 100%;
  border-collapse: collapse;
  font-size: 0.92rem;
  min-width: 680px;
}
.cmp-table th {
  text-align: left;
  background: #f1f5f9;
  color: #334155;
  font-size: 0.82rem;
  text-transform: uppercase;
  letter-spacing: 0.03em;
  padding: 11px 12px;
  border-bottom: 2px solid var(--border);
}
.cmp-table td {
  padding: 13px 12px;
  border-bottom: 1px solid var(--border);
  vertical-align: middle;
}
.provider-cell {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  white-space: nowrap;
}
.cmp-table tbody tr:hover { background: #f8fafc; }
.rank-num {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 24px;
  height: 24px;
  border-radius: 999px;
  background: #0f172a;
  color: #fff;
  font-size: 0.76rem;
  font-weight: 800;
  flex-shrink: 0;
}
.price-strong { font-weight: 800; color: #0f172a; white-space: nowrap; }
.btn-table {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  background: var(--accent);
  color: #fff !important;
  padding: 8px 14px;
  border-radius: 8px;
  font-weight: 700;
  font-size: 0.84rem;
  white-space: nowrap;
  transition: opacity 0.15s ease;
}
.btn-table:hover { opacity: 0.9; text-decoration: none; }
.section-title-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin: 32px 0 14px;
  gap: 12px;
  flex-wrap: wrap;
}
.section-title-row h2 { font-size: 1.28rem; color: var(--text); }
.guides-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 16px;
  margin-bottom: 32px;
}
@media (max-width: 820px) { .guides-grid { grid-template-columns: 1fr; } }
.guide-card {
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: var(--radius);
  padding: 18px 20px;
  box-shadow: var(--shadow);
  display: flex;
  flex-direction: column;
  gap: 8px;
  transition: transform 0.15s ease, border-color 0.15s ease;
}
.guide-card:hover { transform: translateY(-2px); border-color: var(--primary); text-decoration: none; }
.guide-card-badge {
  font-size: 0.74rem;
  font-weight: 700;
  color: var(--primary);
  text-transform: uppercase;
  letter-spacing: 0.04em;
}
.guide-card-title { font-size: 1rem; font-weight: 700; color: var(--text); line-height: 1.35; }
.guide-card-cta { font-size: 0.85rem; font-weight: 700; color: var(--primary); margin-top: auto; }
""".strip()

APP_JS = """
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
  const noResults = document.getElementById("noResults");
  const resetButton = document.getElementById("resetFilters");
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

  if (searchInput) searchInput.addEventListener("input", applyFilter);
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
""".strip()


class SiteBuilder:
    """Generates a fast, multilingual (EN/VI/ES/DE/JA) SEO static site into docs/."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.out_dir = settings.output_dir

    def build(
        self,
        articles: List[PublishedArticle],
        providers_map: Optional[Dict[str, Provider]] = None,
    ) -> Path:
        # Disabled merchant programs must not leak through optional guide or
        # comparison templates, which also receive the provider mapping.
        pmap = {
            key: provider if getattr(provider, "affiliate_enabled", True)
            else replace(provider, affiliate_url="")
            for key, provider in (providers_map or {}).items()
        }
        (self.out_dir / "assets").mkdir(parents=True, exist_ok=True)
        (self.out_dir / ".nojekyll").write_text("", encoding="utf-8")
        (self.out_dir / "assets" / "style.css").write_text(STYLE_CSS, encoding="utf-8")
        (self.out_dir / "assets" / "app.js").write_text(APP_JS, encoding="utf-8")

        now = datetime.now(timezone.utc)
        for lang in self.settings.languages:
            (self.out_dir / lang / "posts").mkdir(parents=True, exist_ok=True)
            (self.out_dir / lang / "guides").mkdir(parents=True, exist_ok=True)
            guides = build_evergreen_guides(lang, now.year, pmap) if self.settings.enable_editorial_guides else []
            if not guides:
                self._archive_guides(lang, build_evergreen_guides(lang, now.year, pmap))
            self._write_index(
                articles=articles,
                lang=lang,
                output_file=self.out_dir / lang / "index.html",
                is_root=False,
                providers_map=pmap,
                guides=guides,
            )
            for article in articles:
                self._write_article(article, articles, lang)
            for guide in guides:
                self._write_guide(guide, guides, articles, lang, pmap)
            for info_page in get_info_pages(lang, self.settings.site_name):
                self._write_info_page(info_page, lang)
            self._write_rss([a for a in articles if a.status == "published"], lang, self.out_dir / lang / "feed.xml")

        # Write root index.html + root feed.xml in default_lang
        default_guides = build_evergreen_guides(self.settings.default_lang, now.year, pmap) if self.settings.enable_editorial_guides else []
        self._write_index(
            articles=articles,
            lang=self.settings.default_lang,
            output_file=self.out_dir / "index.html",
            is_root=True,
            providers_map=pmap,
            guides=default_guides,
        )
        self._write_rss([a for a in articles if a.status == "published"], self.settings.default_lang, self.out_dir / "feed.xml")
        self._write_sitemap([a for a in articles if a.status == "published"], default_guides)
        self._write_robots()
        return self.out_dir / "index.html"

    def _archive_guides(self, lang: str, guides: List[Dict[str, str]]) -> None:
        """Keep old guide URLs reachable without presenting hardcoded prices as current."""
        ui = get_ui(lang)
        for guide in guides:
            title = html.escape(guide["title"])
            page = f'''<!doctype html><html lang="{lang}"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1"><meta name="robots" content="noindex,follow">
<title>{title}</title><link rel="stylesheet" href="../../assets/style.css?v=5"></head>
<body><main class="container article-wrap"><article class="article-main"><h1>{title}</h1>
<p>{html.escape(ui["guide_review_notice"])}</p><p><a href="../index.html">{html.escape(ui["footer_back"])}</a></p>
</article></main>{self._render_footer(lang, "../")}</body></html>'''
            (self.out_dir / lang / "guides" / f'{guide["slug"]}.html').write_text(page, encoding="utf-8")

    @staticmethod
    def _article_outbound(article: PublishedArticle) -> str:
        if article.status != "published":
            return safe_url(article.source_url) or "#"
        return outbound_url(article.affiliate_url, article.source_url)

    @staticmethod
    def _source_note(article: PublishedArticle, ui: dict) -> str:
        checked = parse_date(article.reviewed_at) if article.status == "published" else None
        label = ui["checked_offer"] if checked else ui["status_" + article.status]
        details = [f'<strong>{html.escape(label)}</strong>']
        if checked:
            details.append(f'{html.escape(ui["checked_at"])}: {checked.strftime("%Y-%m-%d %H:%M UTC")}')
        if article.source_published_at or not checked:
            date = article.source_published_at or ui["date_unknown"]
            details.append(f'{html.escape(ui["source_date"])}: {html.escape(date)}')
        deadline = parse_date(article.expires_at)
        if deadline:
            details.append(f'{html.escape(ui["ends_at"])}: {deadline.strftime("%Y-%m-%d %H:%M UTC")}')
        link = safe_url(article.source_url)
        source_link = f'<a href="{html.escape(link)}" target="_blank" rel="nofollow noopener">{html.escape(ui["view_source"])}</a>' if link else ""
        if source_link:
            details.append(source_link)
        notice = ui["checked_terms_notice"] if checked else ui["source_terms_notice"]
        return (f'<div class="source-note" role="note">' + " · ".join(details)
                + f'<p>{html.escape(notice)}</p></div>')

    def _render_lang_switcher(self, current_lang: str, target_pattern: str) -> str:
        """Render language switcher pills. target_pattern uses {lang}."""
        pills = []
        for lang in self.settings.languages:
            ui = get_ui(lang)
            active = " active" if lang == current_lang else ""
            href = target_pattern.format(lang=lang)
            pills.append(
                f'<a class="lang-pill{active}" href="{html.escape(href)}" title="{html.escape(ui["native_name"])}">'
                f'{ui["flag"]} {ui["short"]}</a>'
            )
        return '<div class="lang-switcher">' + "".join(pills) + "</div>"

    def _render_hreflang_tags(self, path_suffix: str) -> str:
        """Emit SEO hreflang alternate links for all enabled languages."""
        base = self.settings.site_base_url
        tags = []
        for lang in self.settings.languages:
            href = f"{base}/{lang}/{path_suffix}" if path_suffix else f"{base}/{lang}/"
            tags.append(f'  <link rel="alternate" hreflang="{lang}" href="{html.escape(href)}">')
        default_href = (
            f"{base}/{self.settings.default_lang}/{path_suffix}"
            if path_suffix
            else f"{base}/"
        )
        tags.append(f'  <link rel="alternate" hreflang="x-default" href="{html.escape(default_href)}">')
        return "\n".join(tags)

    @staticmethod
    def _render_coupon_box(coupon_code: str, ui: dict) -> str:
        if not coupon_code:
            return ""
        safe = html.escape(coupon_code)
        return (
            f'<div class="coupon-row">'
            f'<span class="coupon-code">{safe}</span>'
            f'<button class="btn-copy" type="button" data-copy="{safe}">{html.escape(ui["copy_btn"])}</button>'
            f"</div>"
        )

    def _render_footer(self, lang: str, page_prefix: str = "") -> str:
        """Link to the locale's real pages from any nesting level."""
        ui = get_ui(lang)
        links = "".join(
            f'<a href="{html.escape(page_prefix + slug)}.html">{html.escape(ui["nav_" + slug])}</a>'
            for slug in INFO_PAGE_SLUGS
        )
        return f'''<footer>
    <div class="container">
      <p><strong>{html.escape(self.settings.site_name)}</strong> © {datetime.now(timezone.utc).year} · <a href="{html.escape(page_prefix)}index.html">{html.escape(ui["footer_back"])}</a></p>
      <nav class="footer-links" aria-label="{html.escape(ui["footer_navigation"])}">{links}</nav>
      <p>{html.escape(ui["footer_note"])}</p>
    </div>
  </footer>'''

    @staticmethod
    def _render_affiliate_disclosure(article: PublishedArticle, ui: dict, policy_href: str) -> str:
        if article.status != "published" or not affiliate_ready(article.affiliate_url):
            return ""
        return (
            '<p class="affiliate-notice">'
            f'{html.escape(ui["affiliate_notice"])} '
            f'<a href="{html.escape(policy_href)}">{html.escape(ui["affiliate_policy_link"])}</a></p>'
        )

    def _write_info_page(self, info_page: InfoPage, lang: str) -> None:
        ui = get_ui(lang)
        site_title = html.escape(self.settings.site_name)
        filename = f"{info_page.slug}.html"
        canonical = f"{self.settings.site_base_url}/{lang}/{filename}"
        sections = "\n".join(
            f'<section><h2>{html.escape(heading)}</h2>'
            + "".join(f'<p>{html.escape(paragraph)}</p>' for paragraph in paragraphs)
            + '</section>'
            for heading, paragraphs in info_page.sections
        )
        contact_link = (
            f'<p><a class="btn-primary" href="{CONTACT_URL}" target="_blank" rel="noopener">'
            f'{html.escape(ui["contact_action"])}</a></p>'
            if info_page.slug == "contact" else ""
        )
        schema = {
            "@context": "https://schema.org",
            "@type": {"about": "AboutPage", "contact": "ContactPage"}.get(info_page.slug, "WebPage"),
            "name": info_page.title,
            "description": info_page.description,
            "url": canonical,
            "inLanguage": lang,
            "dateModified": INFO_UPDATED_AT,
            "publisher": {
                "@type": "Organization",
                "name": self.settings.site_name,
                "url": f"{self.settings.site_base_url}/{lang}/about.html",
            },
        }
        page = f'''<!doctype html>
<html lang="{lang}">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{html.escape(info_page.title)} | {site_title}</title>
  <meta name="description" content="{html.escape(info_page.description)}">
  <link rel="canonical" href="{html.escape(canonical)}">
{self._render_hreflang_tags(filename)}
  <meta property="og:title" content="{html.escape(info_page.title)}">
  <meta property="og:description" content="{html.escape(info_page.description)}">
  <meta property="og:type" content="website">
  <meta property="og:url" content="{html.escape(canonical)}">
  <script type="application/ld+json">{json_script(json.dumps(schema, ensure_ascii=False))}</script>
  <link rel="stylesheet" href="../assets/style.css?v=5">
</head>
<body>
  <header class="topbar">
    <div class="container topbar-inner">
      <a class="brand" href="index.html">⚡ {site_title}</a>
      <div class="nav-right">
        <nav class="nav-links"><a href="index.html">{html.escape(ui["nav_home"])}</a><a href="feed.xml">RSS</a></nav>
        {self._render_lang_switcher(lang, f"../{{lang}}/{filename}")}
      </div>
    </div>
  </header>
  <main class="container info-wrap">
    <article class="article-main">
      <h1>{html.escape(info_page.title)}</h1>
      <p class="info-updated">{html.escape(ui["policy_updated"])}: <time datetime="{INFO_UPDATED_AT}">{INFO_UPDATED_AT}</time></p>
      <div class="article-body">{sections}{contact_link}</div>
    </article>
  </main>
  {self._render_footer(lang)}
</body>
</html>'''
        (self.out_dir / lang / filename).write_text(page, encoding="utf-8")

    @staticmethod
    def _clean_outbound_url(affiliate_url: str, source_url: str = "") -> str:
        return outbound_url(affiliate_url, source_url)

    @staticmethod
    def _has_real_ref(url: str) -> bool:
        return affiliate_ready(url)

    def _render_top5_table(
        self,
        lang: str,
        providers_map: Dict[str, Provider],
        guides: List[Dict[str, str]],
        guide_prefix: str,
    ) -> str:
        now = datetime.now(timezone.utc)
        tui = TABLE_UI.get(lang, TABLE_UI["en"])
        month_year = format_month_year(lang, now.year, now.month)
        heading = tui["heading"].format(month_year=month_year)

        rows_html: List[str] = []
        for pick in TOP_5_PICKS:
            prov = providers_map.get(pick.provider_id)
            raw_url = prov.affiliate_url if (
                prov and getattr(prov, "affiliate_enabled", True) and affiliate_ready(prov.affiliate_url)
            ) else "#"
            aff_url = self._clean_outbound_url(raw_url)
            best_for = pick.best_for.get(lang, pick.best_for["en"])
            price = pick.price_label.get(lang, pick.price_label["en"])
            specs = pick.specs.get(lang, pick.specs["en"])
            promo = pick.promo_badge.get(lang, pick.promo_badge["en"])
            rows_html.append(
                f"""
          <tr>
            <td>
              <div class="provider-cell">
                <span class="rank-num">{pick.rank}</span>
                <span class="provider-badge" style="background:{html.escape(pick.badge_color)}">{html.escape(pick.provider_name)}</span>
              </div>
            </td>
            <td><strong>{html.escape(best_for)}</strong></td>
            <td class="price-strong">{html.escape(price)}</td>
            <td style="color:#475569;font-size:0.86rem;">{html.escape(specs)}</td>
            <td><span class="discount-badge">{html.escape(promo)}</span></td>
            <td><a class="btn-table" href="{html.escape(aff_url)}" target="_blank" rel="nofollow sponsored noopener">{html.escape(tui["btn"])}</a></td>
          </tr>"""
            )

        guide_cards = "".join(
            f"""
      <a class="guide-card" href="{html.escape(guide_prefix + g['slug'])}.html">
        <span class="guide-card-badge">{html.escape(g["badge"])}</span>
        <span class="guide-card-title">{html.escape(g["title"])}</span>
        <span class="guide-card-cta">{html.escape(tui["btn"])}</span>
      </a>"""
            for g in guides
        )

        return f"""
    <section class="top5-section">
      <div class="top5-head">
        <div>
          <h2>{html.escape(heading)}</h2>
          <p>{html.escape(tui["sub"])}</p>
        </div>
        <span class="verified-pill">{html.escape(tui["verified"])}</span>
      </div>
      <div class="table-scroll">
        <table class="cmp-table">
          <thead>
            <tr>
              <th>{html.escape(tui["col_provider"])}</th>
              <th>{html.escape(tui["col_best_for"])}</th>
              <th>{html.escape(tui["col_price"])}</th>
              <th>{html.escape(tui["col_specs"])}</th>
              <th>{html.escape(tui["col_promo"])}</th>
              <th>{html.escape(tui["col_action"])}</th>
            </tr>
          </thead>
          <tbody>
            {"".join(rows_html)}
          </tbody>
        </table>
      </div>
    </section>

    <div class="section-title-row">
      <h2>{html.escape(tui["guides_label"])}</h2>
    </div>
    <section class="guides-grid">
      {guide_cards}
    </section>"""

    def _write_index(
        self,
        *,
        articles: List[PublishedArticle],
        lang: str,
        output_file: Path,
        is_root: bool,
        providers_map: Dict[str, Provider],
        guides: List[Dict[str, str]],
    ) -> None:
        ui = {**get_ui(lang), **REVIEW_UI.get(lang, REVIEW_UI["en"])}
        asset_prefix = "assets/" if is_root else "../assets/"
        post_prefix = f"{lang}/posts/" if is_root else "posts/"
        guide_prefix = f"{lang}/guides/" if is_root else "guides/"
        page_prefix = f"{lang}/" if is_root else ""
        home_href = "index.html"
        rss_href = f"{lang}/feed.xml" if is_root else "feed.xml"
        lang_pattern = "{lang}/index.html" if is_root else "../{lang}/index.html"
        top5_html = self._render_top5_table(lang, providers_map, guides, guide_prefix) if self.settings.enable_editorial_guides else ""

        base_url = self.settings.site_base_url
        canonical = f"{base_url}/" if is_root else f"{base_url}/{lang}/"

        # Keep held/expired article URLs available as noindex records, while the
        # storefront shows only offers that have cleared the publication gate.
        ordered_articles = sorted(
            (article for article in articles if article.status == "published"),
            key=lambda x: x.updated_at or x.published_at,
            reverse=True,
        )

        cards_html: List[str] = []
        for a in ordered_articles:
            loc = a.get_lang(lang, fallback=self.settings.default_lang)
            cat_label = ui.get(f"cat_{a.category}", a.category)
            search_blob = f"{loc.title} {a.provider_name} {a.region} {cat_label} {a.coupon_code} {loc.excerpt}"
            post_href = f"{post_prefix}{a.slug}.html"
            outbound = self._article_outbound(a)
            badge = loc.discount_label if a.status == "published" else ui["status_" + a.status]
            coupon_box = self._render_coupon_box(a.coupon_code, ui) if a.status == "published" else ""
            disclosure = self._render_affiliate_disclosure(a, ui, f"{page_prefix}editorial-policy.html")
            cta_label = ui["cta_get_deal"] if a.status == "published" else ui["view_source"]
            cards_html.append(
                f"""
      <article class="card" data-cat="{html.escape(a.category)}" data-search="{html.escape(search_blob)}">
        <div class="card-meta">
          <div style="display:flex;gap:6px;align-items:center;flex-wrap:wrap;">
            <span class="provider-badge" style="background:{safe_color(a.badge_color)}">{html.escape(a.provider_name)}</span>
            <span class="region-badge">{html.escape(a.region)}</span>
          </div>
          <span class="discount-badge">{html.escape(badge)}</span>
        </div>
        <h2><a href="{html.escape(post_href)}">{html.escape(loc.title)}</a></h2>
        <p class="card-excerpt">{html.escape(loc.excerpt)}</p>
        {coupon_box}
        <div class="card-date">{html.escape(ui["label_category"])}: {html.escape(cat_label)} · {html.escape(ui["label_updated"])}: {html.escape((a.updated_at or a.published_at)[:10])}</div>
        {disclosure}
        <div class="card-actions">
          <a class="btn-primary" href="{html.escape(outbound)}" target="_blank" rel="nofollow sponsored noopener">{html.escape(cta_label)}</a>
          <a class="btn-secondary" href="{html.escape(post_href)}">{html.escape(ui["cta_details"])}</a>
        </div>
      </article>"""
            )

        site_title = html.escape(self.settings.site_name)
        tagline = html.escape(ui["hero_tagline"])
        impact_meta = (
            f"  <meta name='impact-site-verification' value='{html.escape(self.settings.impact_site_verification)}'>\n"
            if self.settings.impact_site_verification
            else ""
        )

        page = f"""<!doctype html>
<html lang="{lang}">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
{impact_meta}  <title>{site_title} — {html.escape(ui["hero_title"])}</title>
  <meta name="description" content="{tagline}">
  <link rel="canonical" href="{html.escape(canonical)}">
{self._render_hreflang_tags("")}
  <link rel="alternate" type="application/rss+xml" title="{site_title}" href="{html.escape(base_url)}/{lang}/feed.xml">
  <meta property="og:title" content="{site_title}">
  <meta property="og:description" content="{tagline}">
  <meta property="og:type" content="website">
  <meta property="og:url" content="{html.escape(canonical)}">
  <link rel="stylesheet" href="{asset_prefix}style.css?v=5">
</head>
<body data-copied-prefix="{html.escape(ui["copied_toast"])}">
  <header class="topbar">
    <div class="container topbar-inner">
      <a class="brand" href="{home_href}">⚡ {site_title}</a>
      <div class="nav-right">
        <nav class="nav-links">
          <a href="{home_href}">{html.escape(ui["nav_home"])}</a>
          <a href="{rss_href}">RSS</a>
        </nav>
        {self._render_lang_switcher(lang, lang_pattern)}
      </div>
    </div>
  </header>

  <section class="hero">
    <div class="container">
      <h1>{html.escape(ui["hero_title"])}</h1>
      <p>{tagline}</p>
      <div class="search-bar">
        <input id="searchInput" type="search" placeholder="{html.escape(ui["search_placeholder"])}" aria-label="{html.escape(ui["search_label"])}">
        <span>{html.escape(ui["search_btn"])}</span>
      </div>
    </div>
  </section>

  <main class="container">
    {top5_html}
    <div class="filters">
      <div class="pill-group">
        <button class="pill active" type="button" data-cat="all" aria-pressed="true">{html.escape(ui["filter_all"])}</button>
        <button class="pill" type="button" data-cat="Hosting" aria-pressed="false">{html.escape(ui["cat_Hosting"])}</button>
        <button class="pill" type="button" data-cat="VPS" aria-pressed="false">{html.escape(ui["cat_VPS"])}</button>
        <button class="pill" type="button" data-cat="Cloud" aria-pressed="false">{html.escape(ui["cat_Cloud"])}</button>
        <button class="pill" type="button" data-cat="Tên miền" aria-pressed="false">{html.escape(ui["cat_Tên miền"])}</button>
      </div>
      <div id="visibleCount" class="count-note" data-prefix="{html.escape(ui["showing_prefix"])}" data-suffix="{html.escape(ui["showing_suffix"])}">
        {html.escape(ui["showing_prefix"])} {len(ordered_articles)} {html.escape(ui["showing_suffix"])}
      </div>
    </div>

    <section class="grid">
      {"".join(cards_html) or '<p class="source-note">' + html.escape(ui["empty_offers"]) + '</p>'}
    </section>
    <section id="noResults" class="no-results" role="status" aria-live="polite" hidden>
      <p>{html.escape(ui["no_results"])}</p>
      <button id="resetFilters" class="btn-secondary" type="button">{html.escape(ui["reset_filters"])}</button>
    </section>
  </main>

  {self._render_footer(lang, page_prefix)}
  <div id="toast" class="toast"></div>
  <script src="{asset_prefix}app.js?v=4"></script>
</body>
</html>
"""
        output_file.write_text(page, encoding="utf-8")

    def _write_article(
        self,
        article: PublishedArticle,
        all_articles: List[PublishedArticle],
        lang: str,
    ) -> None:
        ui = {**get_ui(lang), **REVIEW_UI.get(lang, REVIEW_UI["en"])}
        loc = article.get_lang(lang, fallback=self.settings.default_lang)
        site_title = html.escape(self.settings.site_name)
        base_url = self.settings.site_base_url
        rel_path = f"posts/{article.slug}.html"
        canonical = f"{base_url}/{lang}/{rel_path}"
        cat_label = ui.get(f"cat_{article.category}", article.category)

        related = [a for a in all_articles if a.slug != article.slug and a.status == "published"][:5]
        related_html = "".join(
            f'<li><a href="{html.escape(r.slug)}.html">⚡ [{html.escape(r.provider_name)}] {html.escape(r.get_lang(lang, self.settings.default_lang).title)}</a></li>'
            for r in related
        )
        highlights_html = "".join(
            f"<li>{html.escape(item)}</li>" for item in loc.highlights
        )

        json_ld = json.dumps(
            {
                "@context": "https://schema.org",
                "@type": "Article",
                "inLanguage": lang,
                "headline": loc.title,
                "description": loc.meta_description,
                "datePublished": article.published_at,
                "dateModified": article.updated_at or article.published_at,
                "author": {
                    "@type": "Organization", "name": self.settings.site_name,
                    "url": f"{base_url}/{lang}/about.html",
                },
                "mainEntityOfPage": canonical,
            },
            ensure_ascii=False,
        )

        cta_title = ui["cta_box_title"].format(
            provider=article.provider_name, discount=loc.discount_label
        )
        cta_go = ui["cta_go_provider"].format(provider=article.provider_name)
        cta_bottom_btn = ui["cta_bottom_btn"].format(provider=article.provider_name)
        json_ld = json_script(json_ld)
        robots_meta = '<meta name="robots" content="noindex,follow">' if article.status != "published" else ""
        outbound = self._article_outbound(article)
        source_note = self._source_note(article, ui)
        coupon_box = self._render_coupon_box(article.coupon_code, ui) if article.status == "published" else ""
        disclosure = self._render_affiliate_disclosure(article, ui, "../editorial-policy.html")
        status_badge = loc.discount_label if article.status == "published" else ui["status_" + article.status]
        if article.status != "published":
            cta_title = ui["status_" + article.status]
            cta_go = cta_bottom_btn = ui["view_source"]
        page = f"""<!doctype html>
<html lang="{lang}">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{html.escape(loc.title)} | {site_title}</title>
  <meta name="description" content="{html.escape(loc.meta_description)}">
  <link rel="canonical" href="{html.escape(canonical)}">
{self._render_hreflang_tags(rel_path)}
  <meta property="og:title" content="{html.escape(loc.title)}">
  <meta property="og:description" content="{html.escape(loc.meta_description)}">
  <meta property="og:type" content="article">
  <meta property="og:url" content="{html.escape(canonical)}">
  {robots_meta}
  <script type="application/ld+json">{json_ld}</script>
  <link rel="stylesheet" href="../../assets/style.css?v=5">
</head>
<body data-copied-prefix="{html.escape(ui["copied_toast"])}">
  <header class="topbar">
    <div class="container topbar-inner">
      <a class="brand" href="../index.html">⚡ {site_title}</a>
      <div class="nav-right">
        <nav class="nav-links">
          <a href="../index.html">{html.escape(ui["nav_all_deals"])}</a>
          <a href="../feed.xml">RSS</a>
        </nav>
        {self._render_lang_switcher(lang, f"../../{{lang}}/posts/{article.slug}.html")}
      </div>
    </div>
  </header>

  <main class="container article-wrap">
    <article class="article-main">
      <div class="breadcrumbs">
        <a href="../index.html">{html.escape(ui["breadcrumb_home"])}</a> / {html.escape(cat_label)} / {html.escape(article.provider_name)}
      </div>
      <div class="card-meta">
        <div style="display:flex;gap:8px;align-items:center;flex-wrap:wrap;">
          <span class="provider-badge" style="background:{safe_color(article.badge_color)}">{html.escape(article.provider_name)}</span>
          <span class="region-badge">{html.escape(article.region)}</span>
          <span class="discount-badge">{html.escape(status_badge)}</span>
        </div>
        <span class="card-date">{html.escape(ui["label_updated"])}: {html.escape((article.updated_at or article.published_at)[:10])}</span>
      </div>
      <h1>{html.escape(loc.title)}</h1>
      {source_note}

      <div class="cta-box">
        <h3>{html.escape(cta_title)}</h3>
        <p style="margin-bottom:12px;color:#334155;">{html.escape(ui["cta_box_sub"])}</p>
        {coupon_box}
        {disclosure}
        <div style="margin-top:14px;">
          <a class="btn-primary" style="width:100%;padding:13px;" href="{html.escape(outbound)}" target="_blank" rel="nofollow sponsored noopener">
            {html.escape(cta_go)}
          </a>
        </div>
      </div>

      <div class="article-body">
        {sanitize_html(loc.body_html, allow_links=article.status == "published")}
      </div>

      <div class="cta-box" style="margin-top:28px;">
        <h3>{html.escape(ui["cta_bottom_title"])}</h3>
        {disclosure}
        <a class="btn-primary" style="width:100%;padding:13px;margin-top:8px;" href="{html.escape(outbound)}" target="_blank" rel="nofollow sponsored noopener">
          {html.escape(cta_bottom_btn)}
        </a>
      </div>
    </article>

    <aside class="sidebar-card">
      <h3 style="font-size:1.05rem;">{html.escape(ui["sidebar_summary"])}</h3>
      <ul class="highlight-list">
        {highlights_html}
      </ul>
      {coupon_box}
      {disclosure}
      <a class="btn-primary" href="{html.escape(outbound)}" target="_blank" rel="nofollow sponsored noopener">
        {html.escape(ui["sidebar_cta"] if article.status == "published" else ui["view_source"])}
      </a>
      <hr style="border:none;border-top:1px solid var(--border);margin:6px 0;">
      <h3 style="font-size:1.02rem;">{html.escape(ui["sidebar_related"])}</h3>
      <ul class="related-list">
        {related_html}
      </ul>
    </aside>
  </main>

  {self._render_footer(lang, "../")}
  <div id="toast" class="toast"></div>
  <script src="../../assets/app.js?v=4"></script>
</body>
</html>
"""
        (self.out_dir / lang / "posts" / f"{article.slug}.html").write_text(
            page, encoding="utf-8"
        )

    def _write_guide(
        self,
        guide: Dict[str, str],
        all_guides: List[Dict[str, str]],
        articles: List[PublishedArticle],
        lang: str,
        providers_map: Dict[str, Provider],
    ) -> None:
        ui = get_ui(lang)
        site_title = html.escape(self.settings.site_name)
        base_url = self.settings.site_base_url
        slug = guide["slug"]
        rel_path = f"guides/{slug}.html"
        canonical = f"{base_url}/{lang}/{rel_path}"
        today = datetime.now(timezone.utc).strftime("%Y-%m-%d")

        other_guides = "".join(
            f'<li><a href="{html.escape(g["slug"])}.html">📚 {html.escape(g["short_label"])}</a></li>'
            for g in all_guides
            if g["slug"] != slug
        )
        latest_posts = "".join(
            f'<li><a href="../posts/{html.escape(a.slug)}.html">⚡ [{html.escape(a.provider_name)}] {html.escape(a.get_lang(lang, self.settings.default_lang).title)}</a></li>'
            for a in articles[:4]
        )

        json_ld = json.dumps(
            {
                "@context": "https://schema.org",
                "@type": "Article",
                "inLanguage": lang,
                "headline": guide["title"],
                "description": guide["meta_description"],
                "datePublished": today,
                "dateModified": today,
                "author": {
                    "@type": "Organization", "name": self.settings.site_name,
                    "url": f"{base_url}/{lang}/about.html",
                },
                "mainEntityOfPage": canonical,
            },
            ensure_ascii=False,
        )

        top_pick = TOP_5_PICKS[0]
        top_prov = providers_map.get(top_pick.provider_id)
        top_url = self._clean_outbound_url(
            top_prov.affiliate_url if (
                top_prov and getattr(top_prov, "affiliate_enabled", True) and affiliate_ready(top_prov.affiliate_url)
            ) else "#"
        )
        page = f"""<!doctype html>
<html lang="{lang}">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{html.escape(guide["title"])} | {site_title}</title>
  <meta name="description" content="{html.escape(guide["meta_description"])}">
  <link rel="canonical" href="{html.escape(canonical)}">
{self._render_hreflang_tags(rel_path)}
  <meta property="og:title" content="{html.escape(guide["title"])}">
  <meta property="og:description" content="{html.escape(guide["meta_description"])}">
  <meta property="og:type" content="article">
  <meta property="og:url" content="{html.escape(canonical)}">
  <script type="application/ld+json">{json_ld}</script>
  <link rel="stylesheet" href="../../assets/style.css?v=5">
</head>
<body data-copied-prefix="{html.escape(ui["copied_toast"])}">
  <header class="topbar">
    <div class="container topbar-inner">
      <a class="brand" href="../index.html">⚡ {site_title}</a>
      <div class="nav-right">
        <nav class="nav-links">
          <a href="../index.html">{html.escape(ui["nav_all_deals"])}</a>
          <a href="../feed.xml">RSS</a>
        </nav>
        {self._render_lang_switcher(lang, f"../../{{lang}}/guides/{slug}.html")}
      </div>
    </div>
  </header>

  <main class="container article-wrap">
    <article class="article-main">
      <div class="breadcrumbs">
        <a href="../index.html">{html.escape(ui["breadcrumb_home"])}</a> / {html.escape(guide["badge"])}
      </div>
      <div class="card-meta">
        <span class="verified-pill">✓ {html.escape(ui["label_updated"])}: {today}</span>
        <span class="discount-badge">{html.escape(guide["badge"])}</span>
      </div>
      <h1>{html.escape(guide["title"])}</h1>
      <div class="article-body">
        {guide["body_html"]}
      </div>
    </article>

    <aside class="sidebar-card">
      <h3 style="font-size:1.05rem;">🏆 #1 Budget Pick</h3>
      <p style="font-size:0.9rem;color:#475569;"><strong>{html.escape(top_pick.provider_name)}</strong> — {html.escape(top_pick.price_label.get(lang, top_pick.price_label["en"]))}</p>
      {self._render_coupon_box(top_pick.coupon_code, ui)}
      <a class="btn-primary" href="{html.escape(top_url)}" target="_blank" rel="nofollow sponsored noopener">{html.escape(ui["sidebar_cta"])}</a>
      <hr style="border:none;border-top:1px solid var(--border);margin:6px 0;">
      <h3 style="font-size:1.02rem;">📚 Guides</h3>
      <ul class="related-list">{other_guides}</ul>
      <hr style="border:none;border-top:1px solid var(--border);margin:6px 0;">
      <h3 style="font-size:1.02rem;">{html.escape(ui["sidebar_related"])}</h3>
      <ul class="related-list">{latest_posts}</ul>
    </aside>
  </main>

  {self._render_footer(lang, "../")}
  <div id="toast" class="toast"></div>
  <script src="../../assets/app.js?v=4"></script>
</body>
</html>
"""
        (self.out_dir / lang / "guides" / f"{slug}.html").write_text(
            page, encoding="utf-8"
        )

    def _write_sitemap(
        self, articles: List[PublishedArticle], guides: List[Dict[str, str]]
    ) -> None:
        base = self.settings.site_base_url
        today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        urls = [
            f"  <url><loc>{html.escape(base)}/</loc><lastmod>{today}</lastmod><priority>1.0</priority></url>"
        ]
        for lang in self.settings.languages:
            urls.append(
                f"  <url><loc>{html.escape(base)}/{lang}/</loc><lastmod>{today}</lastmod><priority>0.95</priority></url>"
            )
            for slug in INFO_PAGE_SLUGS:
                urls.append(
                    f"  <url><loc>{html.escape(base)}/{lang}/{slug}.html</loc>"
                    f"<lastmod>{INFO_UPDATED_AT}</lastmod><priority>0.5</priority></url>"
                )
            for g in guides:
                urls.append(
                    f"  <url><loc>{html.escape(base)}/{lang}/guides/{html.escape(g['slug'])}.html</loc>"
                    f"<lastmod>{today}</lastmod><priority>0.95</priority></url>"
                )
            for a in articles:
                urls.append(
                    f"  <url><loc>{html.escape(base)}/{lang}/posts/{html.escape(a.slug)}.html</loc>"
                    f"<lastmod>{html.escape((a.updated_at or a.published_at)[:10])}</lastmod><priority>0.8</priority></url>"
                )
        xml = (
            '<?xml version="1.0" encoding="UTF-8"?>\n'
            '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
            + "\n".join(urls)
            + "\n</urlset>\n"
        )
        (self.out_dir / "sitemap.xml").write_text(xml, encoding="utf-8")

    def _write_robots(self) -> None:
        txt = (
            "User-agent: *\n"
            "Allow: /\n"
            f"Sitemap: {self.settings.site_base_url}/sitemap.xml\n"
        )
        (self.out_dir / "robots.txt").write_text(txt, encoding="utf-8")

    def _write_rss(
        self, articles: List[PublishedArticle], lang: str, output_file: Path
    ) -> None:
        ui = get_ui(lang)
        base = self.settings.site_base_url
        items = []
        for a in articles[:20]:
            loc = a.get_lang(lang, fallback=self.settings.default_lang)
            link = f"{base}/{lang}/posts/{a.slug}.html"
            items.append(
                f"    <item>\n"
                f"      <title>{html.escape(loc.title)}</title>\n"
                f"      <link>{html.escape(link)}</link>\n"
                f"      <description>{html.escape(loc.meta_description)}</description>\n"
                f"      <guid>{html.escape(link)}</guid>\n"
                f"    </item>"
            )
        rss = (
            '<?xml version="1.0" encoding="UTF-8"?>\n'
            '<rss version="2.0">\n'
            "  <channel>\n"
            f"    <title>{html.escape(ui['site_title'])}</title>\n"
            f"    <link>{html.escape(base)}/{lang}/</link>\n"
            f"    <description>{html.escape(ui['hero_tagline'])}</description>\n"
            + "\n".join(items)
            + "\n  </channel>\n</rss>\n"
        )
        output_file.write_text(rss, encoding="utf-8")
