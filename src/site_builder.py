from __future__ import annotations

import html
import json
import struct
import zlib
from dataclasses import replace
from datetime import datetime, timezone
from email.utils import format_datetime
from pathlib import Path
from typing import Dict, List, Optional

from .config import Settings
from .evergreen import TABLE_UI, TOP_5_PICKS, build_evergreen_guides, format_month_year
from .i18n import get_ui
from .info_pages import CONTACT_URL, INFO_PAGE_SLUGS, INFO_UPDATED_AT, InfoPage, get_info_pages
from .models import Provider, PublishedArticle
from .safety import affiliate_ready, json_script, outbound_url, parse_date, safe_color, safe_url, sanitize_html

FAVICON_SVG = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64" role="img" aria-label="VPSPromos">
  <defs>
    <linearGradient id="g" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0%" stop-color="#0f172a"/>
      <stop offset="55%" stop-color="#1e3a8a"/>
      <stop offset="100%" stop-color="#2563eb"/>
    </linearGradient>
  </defs>
  <rect width="64" height="64" rx="14" fill="url(#g)"/>
  <path d="M36 10L17 35h13l-3 19 20-26H34l2-18z" fill="#fbbf24"/>
</svg>
"""


def _build_favicon_ico() -> bytes:
    """Build a valid 32x32 PNG-in-ICO favicon using only the Python stdlib."""
    size = 32
    rows = bytearray()
    bolt = {
        (18, 5), (17, 6), (18, 6), (16, 7), (17, 7), (18, 7),
        (15, 8), (16, 8), (17, 8), (14, 9), (15, 9), (16, 9), (17, 9),
        (13, 10), (14, 10), (15, 10), (16, 10), (12, 11), (13, 11), (14, 11), (15, 11),
        (11, 12), (12, 12), (13, 12), (14, 12), (15, 12),
        (10, 13), (11, 13), (12, 13), (13, 13), (14, 13), (15, 13),
        (9, 14), (10, 14), (11, 14), (12, 14), (13, 14), (14, 14), (15, 14), (16, 14),
        (9, 15), (10, 15), (11, 15), (12, 15), (13, 15), (14, 15), (15, 15), (16, 15), (17, 15), (18, 15), (19, 15), (20, 15), (21, 15), (22, 15),
        (14, 16), (15, 16), (16, 16), (17, 16), (18, 16), (19, 16), (20, 16), (21, 16), (22, 16),
        (15, 17), (16, 17), (17, 17), (18, 17), (19, 17), (20, 17), (21, 17),
        (15, 18), (16, 18), (17, 18), (18, 18), (19, 18), (20, 18),
        (15, 19), (16, 19), (17, 19), (18, 19), (19, 19),
        (14, 20), (15, 20), (16, 20), (17, 20), (18, 20),
        (14, 21), (15, 21), (16, 21), (17, 21),
        (14, 22), (15, 22), (16, 22),
        (13, 23), (14, 23), (15, 23),
        (13, 24), (14, 24),
        (13, 25), (14, 25),
        (13, 26),
    }
    for y in range(size):
        rows.append(0)  # PNG filter type 0
        for x in range(size):
            # Rounded corners (radius ~6px)
            cx = min(x, size - 1 - x)
            cy = min(y, size - 1 - y)
            if cx < 5 and cy < 5 and (5 - cx) ** 2 + (5 - cy) ** 2 > 26:
                rows.extend((0, 0, 0, 0))
            elif (x, y) in bolt:
                rows.extend((251, 191, 36, 255))  # #fbbf24 amber gold
            else:
                t = (x + y) / (2 * (size - 1))
                r = int(15 + (37 - 15) * t)
                g = int(23 + (99 - 23) * t)
                b = int(42 + (235 - 42) * t)
                rows.extend((r, g, b, 255))

    def _chunk(tag: bytes, data: bytes) -> bytes:
        crc = zlib.crc32(tag + data) & 0xFFFFFFFF
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", crc)

    ihdr = struct.pack(">IIBBBBB", size, size, 8, 6, 0, 0, 0)
    png = (
        b"\x89PNG\r\n\x1a\n"
        + _chunk(b"IHDR", ihdr)
        + _chunk(b"IDAT", zlib.compress(bytes(rows), 9))
        + _chunk(b"IEND", b"")
    )
    header = struct.pack("<HHH", 0, 1, 1)
    entry = struct.pack("<BBBBHHII", size, size, 0, 0, 1, 32, len(png), 6 + 16)
    return header + entry + png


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
.skip-link {
  position: absolute;
  left: -9999px;
  top: 8px;
  background: #0f172a;
  color: #fff;
  padding: 8px 14px;
  border-radius: 8px;
  font-weight: 700;
  font-size: 0.88rem;
  z-index: 100;
}
.skip-link:focus { left: 12px; }
:focus-visible { outline: 2px solid var(--primary); outline-offset: 2px; }
.source-note { background:#eff6ff; border:1px solid #bfdbfe; border-radius:10px; padding:12px 14px; margin:12px 0; font-size:.88rem; }
.source-note p { margin:6px 0 0; color:#475569; }
.affiliate-notice { color:#475569; font-size:.84rem; margin:8px 0; }
.affiliate-notice a { text-decoration:underline; }
.footer-links { display:flex; flex-wrap:wrap; gap:8px 22px; margin:12px 0; }
.container.info-wrap { max-width:900px; padding-top:32px; padding-bottom:32px; }
.info-wrap .article-main { width:100%; }
.info-updated { color:#475569; font-size:.88rem; margin:12px 0; }
.no-results { padding:28px 24px; margin:12px 0 36px; text-align:center; border:1px solid #e2e8f0; border-radius:14px; background:#fff; }
.no-results p { margin-bottom:14px; color: var(--muted); }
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
  -webkit-font-smoothing: antialiased;
}
a { color: var(--primary); text-decoration: none; }
a:hover { text-decoration: underline; }
.container { max-width: 1140px; margin: 0 auto; padding: 0 20px; }

.topbar {
  background: rgba(255, 255, 255, 0.96);
  backdrop-filter: blur(8px);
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
  display: inline-flex;
  align-items: center;
  gap: 8px;
  letter-spacing: -0.01em;
}
.brand-mark {
  width: 28px;
  height: 28px;
  border-radius: 8px;
  background: linear-gradient(135deg, #0f172a 0%, #1e3a8a 55%, #2563eb 100%);
  color: #fbbf24;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  font-size: 0.95rem;
  flex-shrink: 0;
}
.brand:hover { text-decoration: none; }
.nav-right { display: flex; align-items: center; gap: 14px; flex-wrap: wrap; }
.nav-links { display: flex; gap: 16px; font-size: 0.92rem; font-weight: 600; }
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
  padding: 46px 0 42px;
  margin-bottom: 28px;
}
.hero h1 { font-size: clamp(1.6rem, 3vw, 2.35rem); line-height: 1.24; margin-bottom: 12px; letter-spacing: -0.02em; }
.hero p { color: #dbeafe; max-width: 720px; font-size: 1.02rem; margin-bottom: 20px; }
.hero-stats {
  display: flex;
  flex-wrap: wrap;
  gap: 10px 18px;
  margin-top: 18px;
  font-size: 0.86rem;
  color: #e0e7ff;
}
.hero-stat {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  background: rgba(255, 255, 255, 0.12);
  border: 1px solid rgba(255, 255, 255, 0.18);
  border-radius: 999px;
  padding: 4px 12px;
}
.hero-stat strong { color: #fff; font-weight: 800; }
.search-bar {
  display: flex;
  align-items: center;
  max-width: 600px;
  background: #fff;
  border-radius: 12px;
  padding: 6px;
  box-shadow: 0 12px 32px rgba(15, 23, 42, 0.24);
  gap: 4px;
}
.search-bar input {
  flex: 1;
  min-width: 0;
  border: none;
  outline: none;
  padding: 10px 14px;
  font-size: 0.96rem;
  color: var(--text);
  background: transparent;
}
.search-bar input::-webkit-search-cancel-button {
  -webkit-appearance: none;
  appearance: none;
}
.search-clear {
  border: none;
  background: #f1f5f9;
  color: var(--muted);
  width: 28px;
  height: 28px;
  border-radius: 999px;
  cursor: pointer;
  font-size: 0.9rem;
  font-weight: 700;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}
.search-clear:hover { background: #e2e8f0; color: var(--text); }
.search-bar span {
  display: inline-flex;
  align-items: center;
  padding: 0 14px;
  color: var(--muted);
  font-weight: 600;
  font-size: 0.88rem;
  white-space: nowrap;
}

.filters {
  display: flex;
  flex-wrap: wrap;
  gap: 12px;
  margin-bottom: 24px;
  align-items: center;
  justify-content: space-between;
}
.pill-group { display: flex; flex-wrap: wrap; gap: 8px; }
.pill {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  border: 1px solid var(--border);
  background: var(--surface);
  color: var(--muted);
  padding: 8px 14px;
  border-radius: 999px;
  font-weight: 600;
  font-size: 0.9rem;
  cursor: pointer;
  transition: all 0.15s ease;
}
.pill-count {
  font-size: 0.76rem;
  font-weight: 700;
  background: #f1f5f9;
  color: #475569;
  padding: 1px 7px;
  border-radius: 999px;
}
.pill:hover, .pill.active { background: var(--primary); color: #fff; border-color: var(--primary); }
.pill:hover .pill-count, .pill.active .pill-count { background: rgba(255, 255, 255, 0.22); color: #fff; }
.filter-right {
  display: flex;
  align-items: center;
  gap: 12px;
  flex-wrap: wrap;
}
.sort-select {
  border: 1px solid var(--border);
  background: var(--surface);
  color: var(--text);
  border-radius: 999px;
  padding: 6px 12px;
  font-size: 0.86rem;
  font-weight: 600;
  cursor: pointer;
}
.count-note { color: var(--muted); font-size: 0.9rem; font-weight: 500; }

.grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(320px, 1fr));
  gap: 22px;
  margin-bottom: 48px;
}
.card {
  background: var(--surface);
  border: 1px solid var(--border);
  border-top: 3px solid var(--card-accent, var(--primary));
  border-radius: var(--radius);
  padding: 22px;
  box-shadow: var(--shadow);
  display: flex;
  flex-direction: column;
  gap: 12px;
  transition: transform 0.15s ease, box-shadow 0.15s ease;
}
.card:hover { transform: translateY(-3px); box-shadow: 0 12px 30px rgba(15, 23, 42, 0.1); }
.card-meta { display: flex; align-items: center; justify-content: space-between; gap: 8px; flex-wrap: wrap; }
.provider-badge {
  color: #fff;
  font-size: 0.78rem;
  font-weight: 700;
  padding: 4px 10px 4px 6px;
  border-radius: 999px;
  display: inline-flex;
  align-items: center;
  gap: 6px;
}
.provider-mark {
  width: 18px;
  height: 18px;
  border-radius: 999px;
  background: rgba(255, 255, 255, 0.22);
  display: inline-flex;
  align-items: center;
  justify-content: center;
  font-size: 0.68rem;
  font-weight: 800;
  letter-spacing: -0.02em;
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
.card h2 { font-size: 1.08rem; line-height: 1.38; letter-spacing: -0.01em; }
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
.coupon-code { font-family: ui-monospace, Consolas, monospace; font-weight: 800; font-size: 0.9rem; letter-spacing: 0.2px; color: var(--text); overflow-wrap: anywhere; }
.sidebar-card .coupon-row { padding: 7px 10px; gap: 6px; }
.sidebar-card .coupon-code { font-size: 0.8rem; letter-spacing: 0; }
.btn-copy {
  background: var(--text);
  color: #fff;
  border: none;
  border-radius: 8px;
  padding: 6px 12px;
  font-size: 0.8rem;
  font-weight: 700;
  cursor: pointer;
  flex-shrink: 0;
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
  transition: background 0.15s ease;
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
  cursor: pointer;
}
.btn-secondary:hover { background: #f1f5f9; text-decoration: none; }

.article-wrap {
  display: grid;
  grid-template-columns: minmax(0, 1fr) 320px;
  gap: 28px;
  margin: 28px auto 56px;
  align-items: start;
}
.article-main {
  min-width: 0;
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: var(--radius);
  padding: 32px;
  box-shadow: var(--shadow);
}
.breadcrumbs { font-size: 0.86rem; color: var(--muted); margin-bottom: 14px; }
.article-main h1 { font-size: clamp(1.45rem, 2.8vw, 2.02rem); line-height: 1.3; margin: 12px 0 14px; letter-spacing: -0.02em; }
.article-body h2 { font-size: 1.24rem; margin: 24px 0 10px; color: #0f172a; }
.article-body h3 { font-size: 1.06rem; margin: 18px 0 8px; }
.article-body p { margin-bottom: 14px; color: #1e293b; }
.article-body ul, .article-body ol { margin: 0 0 16px 22px; }
.article-body li { margin-bottom: 8px; }
.article-body code {
  font-family: ui-monospace, Consolas, monospace;
  font-size: 0.88em;
  background: #f1f5f9;
  padding: 1px 5px;
  border-radius: 5px;
  overflow-wrap: anywhere;
}
.article-body table {
  width: 100%;
  max-width: 100%;
  border-collapse: collapse;
  margin: 14px 0 18px;
  font-size: 0.9rem;
  display: block;
  overflow-x: auto;
  -webkit-overflow-scrolling: touch;
}
.article-body th, .article-body td { padding: 9px 11px; border: 1px solid var(--border); text-align: left; }
.article-body th { background: #f1f5f9; font-weight: 700; color: #334155; }

.cta-box {
  background: linear-gradient(135deg, #eff6ff 0%, #fff7ed 100%);
  border: 1.5px solid #bfdbfe;
  border-radius: var(--radius);
  padding: 22px;
  margin: 22px 0;
}
.cta-box h3 { margin-bottom: 8px; font-size: 1.08rem; }
.sidebar-card {
  min-width: 0;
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

.not-found-card {
  max-width: 680px;
  margin: 48px auto 64px;
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: var(--radius);
  padding: 36px 32px;
  box-shadow: var(--shadow);
  text-align: center;
}
.not-found-code {
  display: inline-block;
  font-size: 0.84rem;
  font-weight: 800;
  letter-spacing: 0.08em;
  color: var(--primary);
  background: #eff6ff;
  border: 1px solid #bfdbfe;
  border-radius: 999px;
  padding: 4px 12px;
  margin-bottom: 12px;
}
.not-found-card h1 { font-size: clamp(1.45rem, 3vw, 2rem); margin-bottom: 12px; }
.not-found-card p { color: var(--muted); margin-bottom: 22px; }
.not-found-actions { display: flex; flex-wrap: wrap; gap: 10px; justify-content: center; margin-bottom: 20px; }
.not-found-langs { display: flex; flex-wrap: wrap; gap: 8px; justify-content: center; }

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

@media (max-width: 860px) {
  .article-wrap { grid-template-columns: minmax(0, 1fr); gap: 20px; margin: 20px auto 40px; }
  .article-main { padding: 22px; }
  .sidebar-card { position: static; top: auto; }
  .grid { grid-template-columns: minmax(0, 1fr); }
  .guides-grid { grid-template-columns: minmax(0, 1fr); }
}

@media (max-width: 640px) {
  .container { padding: 0 14px; }
  .topbar { position: static; }
  .topbar-inner { min-height: auto; gap: 6px 10px; padding: 8px 0; }
  .brand { font-size: 1rem; }
  .nav-right { gap: 6px 8px; width: 100%; justify-content: space-between; }
  .nav-links { gap: 10px; font-size: 0.82rem; white-space: nowrap; }
  .lang-switcher { gap: 2px; padding: 2px; }
  .lang-pill { font-size: 0.72rem; padding: 3px 6px; }
  .hero { padding: 28px 0 26px; margin-bottom: 20px; }
  .hero p { font-size: 0.94rem; margin-bottom: 16px; }
  .hero-stats { gap: 8px 10px; margin-top: 14px; font-size: 0.82rem; }
  .search-bar span { display: none; }
  .search-bar input { padding: 10px 12px; font-size: 0.94rem; }
  .filters { gap: 10px; margin-bottom: 18px; }
  .pill { min-height: 38px; padding: 7px 12px; font-size: 0.86rem; }
  .sort-select { min-height: 38px; padding: 7px 12px; font-size: 0.86rem; }
  .card { padding: 18px 16px; }
  .coupon-row { padding: 8px 10px; gap: 8px; }
  .coupon-code { font-size: clamp(0.76rem, 3.3vw, 0.88rem); letter-spacing: 0; }
  .btn-copy { min-height: 36px; padding: 8px 12px; font-size: 0.8rem; }
  .btn-primary, .btn-secondary { min-height: 42px; }
  .article-main { padding: 18px 16px; }
  .article-body th, .article-body td { padding: 8px 9px; font-size: 0.84rem; white-space: nowrap; }
  .cta-box { padding: 16px; }
  .sidebar-card { padding: 18px 16px; }
  .not-found-card { margin: 24px auto 40px; padding: 28px 20px; }
  .toast { left: 16px; right: 16px; bottom: 16px; text-align: center; }
}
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
        (self.out_dir / "favicon.ico").write_bytes(_build_favicon_ico())
        (self.out_dir / "assets" / "favicon.svg").write_text(FAVICON_SVG, encoding="utf-8")
        (self.out_dir / "assets" / "style.css").write_text(STYLE_CSS, encoding="utf-8")
        (self.out_dir / "assets" / "app.js").write_text(APP_JS, encoding="utf-8")

        now = datetime.now(timezone.utc)
        valid_post_files = {f"{article.slug}.html" for article in articles}
        for lang in self.settings.languages:
            posts_dir = self.out_dir / lang / "posts"
            posts_dir.mkdir(parents=True, exist_ok=True)
            for existing in posts_dir.glob("*.html"):
                if existing.name not in valid_post_files:
                    existing.unlink()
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

        # Write root index.html + root feed.xml + custom 404.html in default_lang
        default_guides = build_evergreen_guides(self.settings.default_lang, now.year, pmap) if self.settings.enable_editorial_guides else []
        self._write_index(
            articles=articles,
            lang=self.settings.default_lang,
            output_file=self.out_dir / "index.html",
            is_root=True,
            providers_map=pmap,
            guides=default_guides,
        )
        self._write_404()
        self._write_rss([a for a in articles if a.status == "published"], self.settings.default_lang, self.out_dir / "feed.xml")
        self._write_sitemap([a for a in articles if a.status == "published"], default_guides)
        self._write_robots()
        return self.out_dir / "index.html"

    @staticmethod
    def _head_icons(asset_prefix: str, root_prefix: str) -> str:
        return (
            f'  <link rel="icon" href="{root_prefix}favicon.ico" sizes="any">\n'
            f'  <link rel="icon" type="image/svg+xml" href="{asset_prefix}favicon.svg">\n'
            f'  <meta name="theme-color" content="#1e3a8a">'
        )

    @staticmethod
    def _provider_badge(provider_name: str, badge_color: str) -> str:
        initials = "".join(part[0] for part in provider_name.split()[:2] if part).upper()[:2] or "VP"
        return (
            f'<span class="provider-badge" style="background:{safe_color(badge_color)}">'
            f'<span class="provider-mark" aria-hidden="true">{html.escape(initials)}</span>'
            f'{html.escape(provider_name)}</span>'
        )

    def _write_404(self) -> None:
        default_lang = self.settings.default_lang
        ui = get_ui(default_lang)
        site_title = html.escape(self.settings.site_name)
        lang_links = "".join(
            f'<a class="btn-secondary" href="{lang}/index.html">{get_ui(lang)["flag"]} {html.escape(get_ui(lang)["native_name"])}</a>'
            for lang in self.settings.languages
        )
        localized_copy = {
            lang: {
                "heading": get_ui(lang)["not_found_heading"],
                "body": get_ui(lang)["not_found_body"],
                "home": get_ui(lang)["not_found_home"],
                "href": f"{lang}/index.html",
            }
            for lang in self.settings.languages
        }
        copy_json = json_script(json.dumps(localized_copy, ensure_ascii=False))
        page = f'''<!doctype html>
<html lang="{default_lang}">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <base href="/">
  <meta name="robots" content="noindex,follow">
  <title>{html.escape(ui["not_found_title"])} | {site_title}</title>
{self._head_icons("assets/", "")}
  <link rel="stylesheet" href="assets/style.css?v=7">
</head>
<body>
  <a class="skip-link" href="#main-content">{html.escape(ui["skip_to_content"])}</a>
  <header class="topbar">
    <div class="container topbar-inner">
      <a class="brand" href="index.html"><span class="brand-mark" aria-hidden="true">⚡</span> {site_title}</a>
      <div class="nav-right">
        <nav class="nav-links" aria-label="{html.escape(ui["main_navigation"])}">
          <a href="index.html">{html.escape(ui["nav_home"])}</a>
          <a href="{default_lang}/feed.xml">RSS</a>
        </nav>
        {self._render_lang_switcher(default_lang, "{lang}/index.html")}
      </div>
    </div>
  </header>
  <main id="main-content" class="container">
    <section class="not-found-card">
      <span class="not-found-code">HTTP 404</span>
      <h1 id="nfHeading">{html.escape(ui["not_found_heading"])}</h1>
      <p id="nfBody">{html.escape(ui["not_found_body"])}</p>
      <div class="not-found-actions">
        <a id="nfHome" class="btn-primary" style="flex:0 1 auto;padding:11px 22px;" href="{default_lang}/index.html">{html.escape(ui["not_found_home"])}</a>
      </div>
      <div class="not-found-langs">{lang_links}</div>
    </section>
  </main>
  {self._render_footer(default_lang, f"{default_lang}/")}
  <script>
  (function () {{
    var copy = {copy_json};
    var seg = (window.location.pathname.split("/").filter(Boolean)[0] || "").toLowerCase();
    var loc = copy[seg];
    if (!loc) return;
    document.documentElement.lang = seg;
    var h = document.getElementById("nfHeading");
    var b = document.getElementById("nfBody");
    var a = document.getElementById("nfHome");
    if (h) h.textContent = loc.heading;
    if (b) b.textContent = loc.body;
    if (a) {{ a.textContent = loc.home; a.setAttribute("href", loc.href); }}
  }})();
  </script>
</body>
</html>'''
        (self.out_dir / "404.html").write_text(page, encoding="utf-8")

    def _archive_guides(self, lang: str, guides: List[Dict[str, str]]) -> None:
        """Keep old guide URLs reachable without presenting hardcoded prices as current."""
        ui = get_ui(lang)
        for guide in guides:
            title = html.escape(guide["title"])
            page = f'''<!doctype html><html lang="{lang}"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1"><meta name="robots" content="noindex,follow">
<title>{title}</title>
{self._head_icons("../../assets/", "../../")}
<link rel="stylesheet" href="../../assets/style.css?v=7"></head>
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
        current_ui = get_ui(current_lang)
        pills = []
        for lang in self.settings.languages:
            ui = get_ui(lang)
            active = " active" if lang == current_lang else ""
            aria_current = ' aria-current="page"' if lang == current_lang else ""
            href = target_pattern.format(lang=lang)
            pills.append(
                f'<a class="lang-pill{active}" href="{html.escape(href)}" title="{html.escape(ui["native_name"])}"{aria_current}>'
                f'{ui["flag"]} {ui["short"]}</a>'
            )
        return f'<nav class="lang-switcher" aria-label="{html.escape(current_ui["lang_switcher_label"])}">' + "".join(pills) + "</nav>"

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
{self._head_icons("../assets/", "../")}
  <meta property="og:site_name" content="{site_title}">
  <meta property="og:title" content="{html.escape(info_page.title)}">
  <meta property="og:description" content="{html.escape(info_page.description)}">
  <meta property="og:type" content="website">
  <meta property="og:url" content="{html.escape(canonical)}">
  <meta name="twitter:card" content="summary">
  <script type="application/ld+json">{json_script(json.dumps(schema, ensure_ascii=False))}</script>
  <link rel="stylesheet" href="../assets/style.css?v=7">
</head>
<body>
  <a class="skip-link" href="#main-content">{html.escape(ui["skip_to_content"])}</a>
  <header class="topbar">
    <div class="container topbar-inner">
      <a class="brand" href="index.html"><span class="brand-mark" aria-hidden="true">⚡</span> {site_title}</a>
      <div class="nav-right">
        <nav class="nav-links" aria-label="{html.escape(ui["main_navigation"])}"><a href="index.html">{html.escape(ui["nav_home"])}</a><a href="feed.xml">RSS</a></nav>
        {self._render_lang_switcher(lang, f"../{{lang}}/{filename}")}
      </div>
    </div>
  </header>
  <main id="main-content" class="container info-wrap">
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
                {self._provider_badge(pick.provider_name, pick.badge_color)}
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
        root_prefix = "" if is_root else "../"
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

        cat_counts: Dict[str, int] = {"Hosting": 0, "VPS": 0, "Cloud": 0, "Tên miền": 0}
        for a in ordered_articles:
            if a.category in cat_counts:
                cat_counts[a.category] += 1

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
            updated_stamp = a.updated_at or a.published_at
            cards_html.append(
                f"""
      <article class="card" style="--card-accent:{safe_color(a.badge_color)}" data-cat="{html.escape(a.category)}" data-provider="{html.escape(a.provider_name)}" data-updated="{html.escape(updated_stamp)}" data-search="{html.escape(search_blob)}">
        <div class="card-meta">
          <div style="display:flex;gap:6px;align-items:center;flex-wrap:wrap;">
            {self._provider_badge(a.provider_name, a.badge_color)}
            <span class="region-badge">{html.escape(a.region)}</span>
          </div>
          <span class="discount-badge">{html.escape(badge)}</span>
        </div>
        <h2><a href="{html.escape(post_href)}">{html.escape(loc.title)}</a></h2>
        <p class="card-excerpt">{html.escape(loc.excerpt)}</p>
        {coupon_box}
        <div class="card-date">{html.escape(ui["label_category"])}: {html.escape(cat_label)} · {html.escape(ui["label_updated"])}: {html.escape(updated_stamp[:10])}</div>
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
        initial_suffix = ui["showing_suffix_singular"] if len(ordered_articles) == 1 else ui["showing_suffix"]
        provider_count = len({a.provider_id for a in ordered_articles})
        active_cat_count = len({a.category for a in ordered_articles})
        hero_stats = ""
        if ordered_articles:
            hero_stats = (
                f'<div class="hero-stats">'
                f'<span class="hero-stat"><strong>{len(ordered_articles)}</strong> {html.escape(ui["stat_offers"])}</span>'
                f'<span class="hero-stat"><strong>{provider_count}</strong> {html.escape(ui["stat_providers"])}</span>'
                f'<span class="hero-stat"><strong>{active_cat_count}</strong> {html.escape(ui["stat_categories"])}</span>'
                f'</div>'
            )
        website_schema = json_script(json.dumps(
            {
                "@context": "https://schema.org",
                "@type": "WebSite",
                "name": self.settings.site_name,
                "url": canonical,
                "inLanguage": lang,
                "description": ui["hero_tagline"],
            },
            ensure_ascii=False,
        ))

        page = f"""<!doctype html>
<html lang="{lang}">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
{impact_meta}  <title>{site_title} — {html.escape(ui["hero_title"])}</title>
  <meta name="description" content="{tagline}">
  <link rel="canonical" href="{html.escape(canonical)}">
{self._render_hreflang_tags("")}
{self._head_icons(asset_prefix, root_prefix)}
  <link rel="alternate" type="application/rss+xml" title="{site_title}" href="{html.escape(base_url)}/{lang}/feed.xml">
  <meta property="og:site_name" content="{site_title}">
  <meta property="og:title" content="{site_title}">
  <meta property="og:description" content="{tagline}">
  <meta property="og:type" content="website">
  <meta property="og:url" content="{html.escape(canonical)}">
  <meta name="twitter:card" content="summary">
  <script type="application/ld+json">{website_schema}</script>
  <link rel="stylesheet" href="{asset_prefix}style.css?v=7">
</head>
<body data-copied-prefix="{html.escape(ui["copied_toast"])}">
  <a class="skip-link" href="#main-content">{html.escape(ui["skip_to_content"])}</a>
  <header class="topbar">
    <div class="container topbar-inner">
      <a class="brand" href="{home_href}"><span class="brand-mark" aria-hidden="true">⚡</span> {site_title}</a>
      <div class="nav-right">
        <nav class="nav-links" aria-label="{html.escape(ui["main_navigation"])}">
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
        <button id="clearSearch" class="search-clear" type="button" aria-label="{html.escape(ui["clear_search"])}" hidden>×</button>
        <span>{html.escape(ui["search_btn"])}</span>
      </div>
      {hero_stats}
    </div>
  </section>

  <main id="main-content" class="container">
    {top5_html}
    <div class="filters">
      <div class="pill-group">
        <button class="pill active" type="button" data-cat="all" aria-pressed="true">{html.escape(ui["filter_all"])} <span class="pill-count">{len(ordered_articles)}</span></button>
        <button class="pill" type="button" data-cat="Hosting" aria-pressed="false">{html.escape(ui["cat_Hosting"])} <span class="pill-count">{cat_counts["Hosting"]}</span></button>
        <button class="pill" type="button" data-cat="VPS" aria-pressed="false">{html.escape(ui["cat_VPS"])} <span class="pill-count">{cat_counts["VPS"]}</span></button>
        <button class="pill" type="button" data-cat="Cloud" aria-pressed="false">{html.escape(ui["cat_Cloud"])} <span class="pill-count">{cat_counts["Cloud"]}</span></button>
        <button class="pill" type="button" data-cat="Tên miền" aria-pressed="false">{html.escape(ui["cat_Tên miền"])} <span class="pill-count">{cat_counts["Tên miền"]}</span></button>
      </div>
      <div class="filter-right">
        <select id="sortSelect" class="sort-select" aria-label="{html.escape(ui["sort_label"])}">
          <option value="latest">{html.escape(ui["sort_latest"])}</option>
          <option value="provider">{html.escape(ui["sort_provider"])}</option>
        </select>
        <div id="visibleCount" class="count-note" aria-live="polite" data-prefix="{html.escape(ui["showing_prefix"])}" data-suffix="{html.escape(ui["showing_suffix"])}" data-suffix-singular="{html.escape(ui["showing_suffix_singular"])}">
          {html.escape(ui["showing_prefix"])} {len(ordered_articles)} {html.escape(initial_suffix)}
        </div>
      </div>
    </div>

    <section id="offersGrid" class="grid">
      {"".join(cards_html) or '<p class="source-note">' + html.escape(ui["empty_offers"]) + '</p>'}
    </section>
    <section id="noResults" class="no-results" role="status" aria-live="polite" hidden>
      <p>{html.escape(ui["no_results"])}</p>
      <button id="resetFilters" class="btn-secondary" type="button">{html.escape(ui["reset_filters"])}</button>
    </section>
  </main>

  {self._render_footer(lang, page_prefix)}
  <div id="toast" class="toast" role="status" aria-live="polite"></div>
  <script src="{asset_prefix}app.js?v=5"></script>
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
{self._head_icons("../../assets/", "../../")}
  <meta property="og:site_name" content="{site_title}">
  <meta property="og:title" content="{html.escape(loc.title)}">
  <meta property="og:description" content="{html.escape(loc.meta_description)}">
  <meta property="og:type" content="article">
  <meta property="og:url" content="{html.escape(canonical)}">
  <meta name="twitter:card" content="summary">
  {robots_meta}
  <script type="application/ld+json">{json_ld}</script>
  <link rel="stylesheet" href="../../assets/style.css?v=7">
</head>
<body data-copied-prefix="{html.escape(ui["copied_toast"])}">
  <a class="skip-link" href="#main-content">{html.escape(ui["skip_to_content"])}</a>
  <header class="topbar">
    <div class="container topbar-inner">
      <a class="brand" href="../index.html"><span class="brand-mark" aria-hidden="true">⚡</span> {site_title}</a>
      <div class="nav-right">
        <nav class="nav-links" aria-label="{html.escape(ui["main_navigation"])}">
          <a href="../index.html">{html.escape(ui["nav_all_deals"])}</a>
          <a href="../feed.xml">RSS</a>
        </nav>
        {self._render_lang_switcher(lang, f"../../{{lang}}/posts/{article.slug}.html")}
      </div>
    </div>
  </header>

  <main id="main-content" class="container article-wrap">
    <article class="article-main">
      <div class="breadcrumbs">
        <a href="../index.html">{html.escape(ui["breadcrumb_home"])}</a> / {html.escape(cat_label)} / {html.escape(article.provider_name)}
      </div>
      <div class="card-meta">
        <div style="display:flex;gap:8px;align-items:center;flex-wrap:wrap;">
          {self._provider_badge(article.provider_name, article.badge_color)}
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
  <div id="toast" class="toast" role="status" aria-live="polite"></div>
  <script src="../../assets/app.js?v=5"></script>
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

        json_ld = json_script(json.dumps(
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
        ))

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
{self._head_icons("../../assets/", "../../")}
  <meta property="og:site_name" content="{site_title}">
  <meta property="og:title" content="{html.escape(guide["title"])}">
  <meta property="og:description" content="{html.escape(guide["meta_description"])}">
  <meta property="og:type" content="article">
  <meta property="og:url" content="{html.escape(canonical)}">
  <meta name="twitter:card" content="summary">
  <script type="application/ld+json">{json_ld}</script>
  <link rel="stylesheet" href="../../assets/style.css?v=7">
</head>
<body data-copied-prefix="{html.escape(ui["copied_toast"])}">
  <a class="skip-link" href="#main-content">{html.escape(ui["skip_to_content"])}</a>
  <header class="topbar">
    <div class="container topbar-inner">
      <a class="brand" href="../index.html"><span class="brand-mark" aria-hidden="true">⚡</span> {site_title}</a>
      <div class="nav-right">
        <nav class="nav-links" aria-label="{html.escape(ui["main_navigation"])}">
          <a href="../index.html">{html.escape(ui["nav_all_deals"])}</a>
          <a href="../feed.xml">RSS</a>
        </nav>
        {self._render_lang_switcher(lang, f"../../{{lang}}/guides/{slug}.html")}
      </div>
    </div>
  </header>

  <main id="main-content" class="container article-wrap">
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
  <div id="toast" class="toast" role="status" aria-live="polite"></div>
  <script src="../../assets/app.js?v=5"></script>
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
        feed_url = f"{base}/feed.xml" if output_file.parent == self.out_dir else f"{base}/{lang}/feed.xml"
        build_date = format_datetime(datetime.now(timezone.utc), usegmt=True)
        items = []
        for a in articles[:20]:
            loc = a.get_lang(lang, fallback=self.settings.default_lang)
            link = f"{base}/{lang}/posts/{a.slug}.html"
            dt = parse_date(a.updated_at) or parse_date(a.published_at)
            pub_date_xml = f"\n      <pubDate>{format_datetime(dt, usegmt=True)}</pubDate>" if dt else ""
            items.append(
                f"    <item>\n"
                f"      <title>{html.escape(loc.title)}</title>\n"
                f"      <link>{html.escape(link)}</link>\n"
                f"      <description>{html.escape(loc.meta_description)}</description>\n"
                f"      <guid isPermaLink=\"true\">{html.escape(link)}</guid>{pub_date_xml}\n"
                f"    </item>"
            )
        rss = (
            '<?xml version="1.0" encoding="UTF-8"?>\n'
            '<rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom">\n'
            "  <channel>\n"
            f"    <title>{html.escape(ui['site_title'])}</title>\n"
            f"    <link>{html.escape(base)}/{lang}/</link>\n"
            f"    <atom:link href=\"{html.escape(feed_url)}\" rel=\"self\" type=\"application/rss+xml\" />\n"
            f"    <language>{html.escape(lang)}</language>\n"
            f"    <lastBuildDate>{build_date}</lastBuildDate>\n"
            f"    <description>{html.escape(ui['hero_tagline'])}</description>\n"
            + "\n".join(items)
            + "\n  </channel>\n</rss>\n"
        )
        output_file.write_text(rss, encoding="utf-8")
