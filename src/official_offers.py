"""Recheck a small allowlist of official Tino product listings without an LLM.

Only visible, server-rendered pricing cards are evidence. JavaScript data,
JSON-LD, hidden prices and checkout state are deliberately not consulted.
"""
from __future__ import annotations

import hashlib
import html
import json
import re
from dataclasses import dataclass, field
from datetime import datetime
from html.parser import HTMLParser
from typing import Any, Iterator
from urllib.parse import parse_qs, urljoin, urlsplit

from .http_client import MAX_FEED_BYTES, http_get
from .models import LocalizedContent, Provider, PublishedArticle


HOSTING_URL = "https://tino.vn/hosting-gia-re"
VPS_URL = "https://tino.vn/vps-gia-re"
_PLANS = {
    HOSTING_URL: ("wh_mini", "WH Mini", "Hosting", "tino-wh-mini-hosting-plan"),
    VPS_URL: ("vps_20gb_nvme", "VPS 20 GB NVMe", "VPS", "tino-vps-20gb-nvme-plan"),
}
_VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "param", "source", "track", "wbr"}
_SKIP = {"head", "script", "style", "template", "noscript", "svg", "iframe", "object"}
_MONEY = r"(?:[1-9]\d{0,2}(?:\.\d{3})+|[1-9]\d*)\s*(?:đ|₫|VND)"


def _clean(value: str) -> str:
    return " ".join(value.split())


@dataclass
class _Node:
    tag: str
    attrs: dict[str, str | None]
    children: list[Any] = field(default_factory=list)
    closed: bool = False

    def text(self) -> str:
        return _clean(" ".join(child.text() if isinstance(child, _Node) else child for child in self.children))

    def find(self, *, tag: str = "", css_class: str = "") -> Iterator[_Node]:
        for child in self.children:
            if not isinstance(child, _Node):
                continue
            if (not tag or child.tag == tag) and (not css_class or css_class in (child.attrs.get("class") or "").split()):
                yield child
            yield from child.find(tag=tag, css_class=css_class)


class _VisibleHTML(HTMLParser):
    """A bounded tree of displayed HTML, including user-expandable details."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.root = _Node("root", {})
        self.stack: list[tuple[str, _Node | None]] = [("root", self.root)]
        self.node_count = 0

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        data = dict(attrs)
        classes = set((data.get("class") or "").split())
        style = data.get("style") or ""
        hidden = (
            self.stack[-1][1] is None or tag in _SKIP or "hidden" in data
            or (data.get("aria-hidden") or "").lower() == "true"
            or bool(classes & {"hidden", "!hidden", "invisible", "sr-only"})
            or bool(re.search(r"(?:^|;)\s*(?:display\s*:\s*none|visibility\s*:\s*hidden|content-visibility\s*:\s*hidden)\s*(?:!important\s*)?(?:;|$)", style, re.I))
        )
        node = None
        if not hidden:
            self.node_count += 1
            if self.node_count > 20000:
                raise ValueError("Official page has too many HTML elements")
            node = _Node(tag, data, closed=tag in _VOID)
            parent = self.stack[-1][1]
            if parent is not None:
                parent.children.append(node)
        if tag not in _VOID:
            if len(self.stack) >= 128:
                raise ValueError("Official page HTML is nested too deeply")
            self.stack.append((tag, node))

    def handle_endtag(self, tag: str) -> None:
        for index in range(len(self.stack) - 1, 0, -1):
            if self.stack[index][0] == tag:
                node = self.stack[index][1]
                if node is not None:
                    node.closed = True
                del self.stack[index:]
                return

    def handle_data(self, data: str) -> None:
        node = self.stack[-1][1]
        if node is not None and data.strip():
            node.children.append(data)


def _one(node: _Node, css_class: str, *, tag: str = "") -> _Node:
    matches = list(node.find(tag=tag, css_class=css_class))
    if len(matches) != 1 or not matches[0].closed:
        raise ValueError(f"Missing or ambiguous visible {css_class}")
    return matches[0]


def _money(value: str) -> int:
    if not re.fullmatch(_MONEY, value, re.I):
        raise ValueError("Unrecognised VND price")
    amount = int(re.sub(r"[^0-9]", "", value))
    if not 0 < amount <= 10**12:
        raise ValueError("VND price is outside supported range")
    return amount


def _tino_url(value: str, *, base: str = "", cart: bool = False) -> str:
    if not value or any(ord(c) < 33 or ord(c) == 127 for c in value) or "\\" in value:
        raise ValueError("Unsafe Tino URL")
    absolute = urljoin(base, value) if base else value
    parsed = urlsplit(absolute)
    if (parsed.scheme != "https" or parsed.hostname != "tino.vn"
            or parsed.username is not None or parsed.password is not None
            or parsed.port not in (None, 443) or parsed.fragment):
        raise ValueError("URL must stay on the official HTTPS Tino host")
    if cart and not (parsed.path == "/cart" or parsed.path.startswith("/cart/")):
        raise ValueError("Product card does not link to a Tino cart")
    return absolute


def _specs(card: _Node, plan_key: str) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    lines = [
        {"text": item.text(), "included": "is-off" not in (item.attrs.get("class") or "").split()}
        for item in card.find(tag="li")
    ]
    visible = [item["text"] for item in lines if item["included"]]
    patterns = {
        "cpu": r"CPU\s+(\d+)\s+(core|vCPU)",
        "ram": r"RAM\s+(\d+)\s*GB",
        "storage": r"Dung lượng\s+(\d+)\s*GB\s+(NVMe|SSD)",
        "websites": r"(\d+)\s+websites?",
        "network": r"Network\s+(\d+)\s*Mbps\s+(shared|dedicated)",
    }
    required = ("cpu", "ram", "storage", "websites" if plan_key == "wh_mini" else "network")
    found: dict[str, re.Match[str]] = {}
    for key in required:
        matches = [match for line in visible if (match := re.fullmatch(patterns[key], line, re.I))]
        if len(matches) != 1 or int(matches[0].group(1)) <= 0:
            raise ValueError(f"Missing or conflicting {key} specification")
        found[key] = matches[0]
    specs: dict[str, Any] = {
        "cpu_count": int(found["cpu"].group(1)),
        "cpu_unit": "vCPU" if found["cpu"].group(2).lower() == "vcpu" else "core",
        "ram_gb": int(found["ram"].group(1)),
        "storage_gb": int(found["storage"].group(1)),
        "storage_type": "NVMe" if found["storage"].group(2).lower() == "nvme" else "SSD",
    }
    if plan_key == "wh_mini":
        specs["websites"] = int(found["websites"].group(1))
    else:
        if specs["storage_gb"] != 20 or specs["storage_type"] != "NVMe":
            raise ValueError("VPS storage conflicts with the selected plan name")
        specs["network_mbps"] = int(found["network"].group(1))
        specs["network_shared"] = found["network"].group(2).lower() == "shared"
    return specs, lines


def parse_official_offer(source_html: str, source_url: str) -> dict[str, Any]:
    """Return validated listing facts, or fail closed with ValueError.

    This public helper is deterministic and does no network I/O. Facts include
    every visible specification line so a material plan change invalidates the
    fingerprint, even when it is not one of the short summary's specifications.
    """
    if source_url not in _PLANS:
        raise ValueError("Official source URL is not allowlisted")
    if len(source_html.encode("utf-8")) > MAX_FEED_BYTES:
        raise ValueError("Official page exceeds size limit")
    parser = _VisibleHTML()
    parser.feed(source_html)
    parser.close()
    plan_key, plan_name, _, _ = _PLANS[source_url]
    matching = []
    for card in parser.root.find(tag="article", css_class="pc"):
        names = list(card.find(css_class="pc__name"))
        if any(name.text().casefold() == plan_name.casefold() for name in names):
            matching.append(card)
    if len(matching) != 1 or not matching[0].closed:
        raise ValueError("Required product card is missing or ambiguous")
    card = matching[0]
    if _one(card, "pc__name", tag="h3").text().casefold() != plan_name.casefold():
        raise ValueError("Conflicting plan heading")
    if re.search(r"hết hàng|sold\s*out|out\s*of\s*stock|unavailable|ngừng bán", card.text(), re.I):
        raise ValueError("Product card reports the plan as unavailable")
    was = _money(_one(card, "pc__was").text())
    monthly_match = re.fullmatch(rf"({_MONEY})\s*/\s*tháng", _one(card, "pc__now").text(), re.I)
    if not monthly_match:
        raise ValueError("Missing visible monthly-equivalent price")
    monthly = _money(monthly_match.group(1))
    total_match = re.fullmatch(
        rf"Thanh toán\s+({_MONEY})\s+cho chu kỳ\s+(\d+)\s+(năm|tháng)\s*\.?",
        _one(card, "hz-total").text(), re.I,
    )
    if not total_match:
        raise ValueError("Missing visible upfront total or billing commitment")
    total = _money(total_match.group(1))
    months = int(total_match.group(2)) * (12 if total_match.group(3).lower() == "năm" else 1)
    if not 1 <= months <= 120 or total != monthly * months:
        raise ValueError("Upfront total conflicts with monthly equivalent and billing term")
    off = re.fullmatch(r"[−–-]?(\d{1,2})\s*%", _one(card, "pc__off").text())
    if not off or not 0 < int(off.group(1)) < 100:
        raise ValueError("Missing or invalid visible discount")
    discount = int(off.group(1))
    if monthly * 100 != was * (100 - discount):
        raise ValueError("Discount conflicts with the displayed comparison price")
    buy = _one(card, "pc__cta", tag="a")
    if (buy.text().casefold() != "mua ngay" or "disabled" in buy.attrs
            or (buy.attrs.get("aria-disabled") or "").lower() == "true"
            or set((buy.attrs.get("class") or "").split()) & {"disabled", "is-disabled", "pointer-events-none"}):
        raise ValueError("Product card has no enabled visible purchase button")
    buy_url = _tino_url(buy.attrs.get("href") or "", base=source_url, cart=True)
    query = parse_qs(urlsplit(buy_url).query, keep_blank_values=True)
    for parameter in ("chu-ky", "ck"):
        if parameter in query and query[parameter] != [str(months)]:
            raise ValueError("Purchase URL billing term conflicts with the visible card")
    if plan_key == "wh_mini" and "goi" in query and query["goi"] != ["wh-mini"]:
        raise ValueError("Purchase URL points to a different hosting plan")
    specs, specification_lines = _specs(card, plan_key)
    visible_page = parser.root.text()
    tax_excluded = bool(re.search(r"Giá chưa (?:bao )?gồm VAT\b", visible_page, re.I))
    tax_included = bool(re.search(r"Giá (?:đã )?(?:bao )?gồm VAT\b", visible_page, re.I))
    if tax_excluded and tax_included:
        raise ValueError("Official page contains conflicting VAT statements")
    # The VPS page has no verified tax statement; never inherit hosting VAT.
    vat_excluded = plan_key == "wh_mini" and tax_excluded
    return {
        "source_url": source_url,
        "plan_key": plan_key,
        "plan_name": plan_name,
        "currency": "VND",
        "regular_monthly_vnd": was,
        "monthly_equivalent_vnd": monthly,
        "upfront_total_vnd": total,
        "billing_months": months,
        "discount_percent": discount,
        "specs": specs,
        "specifications": specification_lines,
        "vat_status": "excluded" if vat_excluded else "unknown",
        "tax_evidence": "Giá chưa gồm VAT" if vat_excluded else "",
        "availability": "provider_listing_with_buy_cta",
        "buy_url": buy_url,
        "renewal_price_vnd": None,
        "expires_at": None,
        "coupon_code": "",
    }


_COPY = {
    "en": {
        "title": "Tino {plan}: {total} upfront for {months} months",
        "intro": "Tino lists {plan} at a monthly equivalent of {monthly}, with {total} paid upfront for {months} months.",
        "prepay": "Upfront payment: {total} for the full {months} months.",
        "monthly": "Monthly equivalent: {monthly}; payment covers the whole term.",
        "discount": "{discount}% · {months} months upfront",
        "reference": "The card compares this rate with {was} per month and displays a {discount}% reduction. The comparison price is not a confirmed renewal quote.",
        "tax_extra": "The hosting page says prices exclude VAT.",
        "tax_unknown": "Tax treatment must be checked at checkout.",
        "heading": "Plan and payment terms",
        "availability": "The official product card displays a purchase button. This verifies the provider listing; final order availability and the payable total still need confirmation at checkout.",
        "unknown": "Renewal pricing, the promotion end date and any coupon requirements have not been verified. Check the selected plan and prepaid term before paying.",
        "source": "Official product page",
        "websites": "website(s)", "shared": "shared", "dedicated": "dedicated",
    },
    "vi": {
        "title": "Tino {plan}: trả trước {total} cho {months} tháng",
        "intro": "Tino niêm yết {plan} tương đương {monthly}/tháng khi thanh toán trước {total} cho trọn {months} tháng.",
        "prepay": "Trả trước: {total} cho toàn bộ {months} tháng.",
        "monthly": "Giá quy đổi: {monthly}/tháng; thanh toán cả kỳ ngay khi mua.",
        "discount": "Giảm {discount}% · trả trước {months} tháng",
        "reference": "Thẻ sản phẩm đối chiếu với mức {was}/tháng và hiển thị giảm {discount}%. Giá đối chiếu chưa phải báo giá gia hạn được xác nhận.",
        "tax_extra": "Trang hosting ghi rõ giá chưa gồm VAT.",
        "tax_unknown": "Cần kiểm tra thuế tại bước thanh toán.",
        "heading": "Cấu hình và kỳ thanh toán",
        "availability": "Thẻ sản phẩm chính thức có nút mua. Lần kiểm tra này xác nhận thông tin niêm yết; khả năng đặt hàng và số tiền cuối cùng cần được kiểm tra tại bước thanh toán.",
        "unknown": "Chưa xác minh giá gia hạn, ngày kết thúc ưu đãi hoặc yêu cầu mã giảm giá. Kiểm tra đúng gói và kỳ trả trước trước khi thanh toán.",
        "source": "Trang sản phẩm chính thức",
        "websites": "website", "shared": "dùng chung", "dedicated": "riêng",
    },
    "es": {
        "title": "Tino {plan}: {total} por adelantado por {months} meses",
        "intro": "Tino anuncia {plan} por el equivalente de {monthly} al mes, al pagar {total} por adelantado por {months} meses.",
        "prepay": "Pago anticipado: {total} por los {months} meses completos.",
        "monthly": "Equivalente mensual: {monthly}; se paga todo el plazo al contratar.",
        "discount": "{discount}% · anticipo de {months} meses",
        "reference": "La ficha compara la tarifa con {was} al mes e indica una reducción del {discount}%. Esa referencia no confirma el precio de renovación.",
        "tax_extra": "La página de hosting indica que el IVA no está incluido.",
        "tax_unknown": "Confirma los impuestos al tramitar el pedido.",
        "heading": "Plan y condiciones de pago",
        "availability": "La ficha oficial muestra un botón de compra. La comprobación verifica el anuncio del proveedor; la disponibilidad final y el total a pagar deben confirmarse al tramitar el pedido.",
        "unknown": "No se han verificado la renovación, la fecha final de la promoción ni los requisitos de cupones. Revisa el plan y el periodo anticipado antes de pagar.",
        "source": "Página oficial del producto",
        "websites": "sitio(s) web", "shared": "compartidos", "dedicated": "dedicados",
    },
    "de": {
        "title": "Tino {plan}: {total} Vorauszahlung für {months} Monate",
        "intro": "Tino nennt für {plan} rechnerisch {monthly} pro Monat bei einer Vorauszahlung von {total} für {months} Monate.",
        "prepay": "Vorauszahlung: {total} für die gesamten {months} Monate.",
        "monthly": "Rechnerischer Monatspreis: {monthly}; die gesamte Laufzeit wird im Voraus bezahlt.",
        "discount": "{discount}% · {months} Monate Vorauszahlung",
        "reference": "Die Produktkarte nennt {was} pro Monat als Vergleich und einen Nachlass von {discount}%. Der Vergleichspreis bestätigt keinen Verlängerungspreis.",
        "tax_extra": "Laut Hostingseite verstehen sich die Preise ohne Mehrwertsteuer.",
        "tax_unknown": "Die steuerliche Behandlung muss beim Bestellen geprüft werden.",
        "heading": "Tarif und Zahlungsbedingungen",
        "availability": "Die offizielle Produktkarte zeigt eine Kaufschaltfläche. Geprüft wurde das Angebot des Anbieters; die endgültige Bestellbarkeit und der Zahlbetrag müssen im Bestellprozess bestätigt werden.",
        "unknown": "Verlängerungspreis, Aktionsende und mögliche Gutscheinvorgaben sind nicht verifiziert. Vor der Zahlung Tarif und vorausbezahlte Laufzeit prüfen.",
        "source": "Offizielle Produktseite",
        "websites": "Website(s)", "shared": "geteilt", "dedicated": "dediziert",
    },
    "ja": {
        "title": "Tino {plan}：{months}か月分を一括払い、{total}",
        "intro": "Tinoの{plan}は、{months}か月分の{total}を前払いする場合、月額換算で{monthly}と掲載されています。",
        "prepay": "前払い総額：{months}か月分で{total}。",
        "monthly": "月額換算：{monthly}。契約期間全体の料金を購入時に支払います。",
        "discount": "{discount}%割引・{months}か月分前払い",
        "reference": "商品欄の比較価格は月額{was}で、{discount}%割引と表示されています。この比較価格は確認済みの更新料金ではありません。",
        "tax_extra": "ホスティングのページにはVAT別と記載されています。",
        "tax_unknown": "税金の扱いは注文画面で確認してください。",
        "heading": "仕様と支払い条件",
        "availability": "公式の商品欄には購入ボタンがあります。確認したのは事業者の掲載内容で、最終的な注文可否と支払総額は注文画面で確認が必要です。",
        "unknown": "更新料金、キャンペーン終了日、クーポンの条件は未確認です。支払前にプランと前払い期間を確認してください。",
        "source": "公式商品ページ",
        "websites": "サイト", "shared": "共有", "dedicated": "専用",
    },
}


def _localized(facts: dict[str, Any], lang: str) -> LocalizedContent:
    copy = _COPY[lang]

    def price(amount: int) -> str:
        number = f"{amount:,}"
        if lang in {"vi", "es", "de"}:
            number = number.replace(",", ".")
        return number + ("đ" if lang == "vi" else " VND")

    values = {
        "plan": facts["plan_name"], "months": facts["billing_months"],
        "total": price(facts["upfront_total_vnd"]), "monthly": price(facts["monthly_equivalent_vnd"]),
        "was": price(facts["regular_monthly_vnd"]), "discount": facts["discount_percent"],
    }
    spec = facts["specs"]
    specs = f"{spec['cpu_count']} {spec['cpu_unit']} · {spec['ram_gb']} GB RAM · {spec['storage_gb']} GB {spec['storage_type']}"
    if "websites" in spec:
        specs += f" · {spec['websites']} {copy['websites']}"
    if "network_mbps" in spec:
        specs += f" · {spec['network_mbps']} Mbps {copy['shared'] if spec['network_shared'] else copy['dedicated']}"
    tax = copy["tax_extra" if facts["vat_status"] == "excluded" else "tax_unknown"]
    intro = copy["intro"].format(**values)
    highlights = [copy["prepay"].format(**values), copy["monthly"].format(**values), specs, tax]
    body = "<p>" + html.escape(intro) + "</p><h2>" + html.escape(copy["heading"]) + "</h2><ul>"
    body += "".join("<li>" + html.escape(item) + "</li>" for item in highlights) + "</ul>"
    for text in (copy["reference"].format(**values), copy["availability"], copy["unknown"]):
        body += "<p>" + html.escape(text) + "</p>"
    body += '<p><a href="' + html.escape(facts["source_url"], quote=True) + '">' + html.escape(copy["source"]) + "</a></p>"
    return LocalizedContent(
        title=copy["title"].format(**values), meta_description=intro,
        discount_label=copy["discount"].format(**values), excerpt=intro,
        body_html=body, highlights=highlights,
    )


def _article(facts: dict[str, Any], provider: Provider, now: datetime) -> PublishedArticle:
    source_url = facts["source_url"]
    affiliate_url = provider.affiliate_landing_urls.get(source_url, provider.affiliate_url)
    if affiliate_url:
        _tino_url(affiliate_url)
    translations = {lang: _localized(facts, lang) for lang in _COPY}
    primary = translations["en"]
    stamp = now.isoformat()
    fingerprint = hashlib.sha256(json.dumps(facts, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode("utf-8")).hexdigest()
    return PublishedArticle(
        source_id="official_tinohost_" + facts["plan_key"], slug=_PLANS[source_url][3],
        provider_id=provider.id, provider_name=provider.name, region=provider.region,
        badge_color=provider.badge_color, category=_PLANS[source_url][2],
        coupon_code="", affiliate_url=affiliate_url, source_url=source_url,
        published_at=now.date().isoformat(), source_published_at="",
        title=primary.title, meta_description=primary.meta_description,
        discount_label=primary.discount_label, excerpt=primary.excerpt,
        body_html=primary.body_html, highlights=primary.highlights,
        translations=translations, source_title=facts["plan_name"],
        source_fingerprint=fingerprint, last_seen_at=stamp, updated_at=stamp,
        expires_at="", status="published", review_reason="", reviewed_at=stamp,
        verification_method="official_product_page",
    )


def collect_official_offers(
    providers: list[Provider], *, now: datetime, stats: dict | None = None,
) -> list[PublishedArticle]:
    """Refresh configured Tino listing pages, returning only validated articles.

    Any failed page appears in unavailable_source_urls so the caller can
    immediately hold its previous article instead of serving a stale price.
    No configured offer_pages means no network traffic.
    """
    report: dict[str, Any] = {
        "pages_total": 0, "pages_ok": 0, "pages_failed": 0, "offers": 0,
        "unavailable_source_urls": [], "errors": [],
    }
    articles = []
    seen: set[str] = set()
    for provider in providers:
        if provider.id != "tinohost":
            continue
        for source_url in provider.offer_pages:
            if source_url in seen:
                continue
            seen.add(source_url)
            report["pages_total"] += 1
            try:
                if source_url not in _PLANS:
                    raise ValueError("Official source URL is not allowlisted")
                response = http_get(
                    source_url, timeout=18, public_only=True,
                    allowed_hosts={"tino.vn"}, max_bytes=MAX_FEED_BYTES,
                    headers={"User-Agent": "VPSPromosBot/1.0 (+https://vpspromos.com/)", "Accept": "text/html"},
                )
                if response.status_code != 200:
                    raise ValueError(f"Official page returned HTTP {response.status_code}")
                content_type = next((value for key, value in response.headers.items() if key.lower() == "content-type"), "")
                if content_type and content_type.split(";", 1)[0].strip().lower() not in {"text/html", "application/xhtml+xml"}:
                    raise ValueError("Official page did not return HTML")
                facts = parse_official_offer(response.text, source_url)
                articles.append(_article(facts, provider, now))
                report["pages_ok"] += 1
            except Exception as error:
                report["pages_failed"] += 1
                report["unavailable_source_urls"].append(source_url)
                report["errors"].append({"source_url": source_url, "error": f"{type(error).__name__}: {str(error)[:220]}"})
    report["offers"] = len(articles)
    if stats is not None:
        stats.update(report)
    return articles
