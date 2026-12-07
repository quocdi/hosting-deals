import unittest
from datetime import datetime, timedelta, timezone
from unittest.mock import patch

from src.http_client import HttpResponse, MAX_FEED_BYTES
from src.models import Provider
from src.official_offers import HOSTING_URL, VPS_URL, collect_official_offers, parse_official_offer


NOW = datetime(2026, 12, 7, 10, tzinfo=timezone.utc)


def provider(pages=None):
    return Provider(
        id="tinohost", name="Tino", category="Hosting", badge_color="#008000",
        feeds=[], affiliate_url="https://tino.vn/?affid=16082",
        offer_pages=[] if pages is None else pages,
    )


def page(kind="hosting", *, was=None, monthly=None, total=None, term="5 năm", discount=45):
    hosting = kind == "hosting"
    name = "WH Mini" if hosting else "VPS 20 GB NVMe"
    was = was if was is not None else (39000 if hosting else 199000)
    monthly = monthly if monthly is not None else (21450 if hosting else 109450)
    total = total if total is not None else (1287000 if hosting else 6567000)
    money = lambda n: f"{n:,}".replace(",", ".") + "đ"
    href = "/cart?goi=wh-mini&amp;chu-ky=60" if hosting else "/cart"
    specs = (
        '<li>Dung lượng<b>1GB NVMe</b></li><li><b>1</b>website</li>'
        '<li>CPU<b>1 core</b></li><li>RAM<b>1 GB</b></li>'
        if hosting else
        '<li><span>CPU <b>1 vCPU</b></span></li><li>Ram <b>1GB</b></li>'
        '<li>Dung lượng <b>20GB NVMe</b></li><li>Network <b>200Mbps shared</b></li>'
    )
    tax = '<p class="hz-plans__foot">Giá chưa gồm VAT.</p>' if hosting else ""
    return f'''<html><body><article class="pc flex" data-now='["1đ"]'>
      <span class="pc__off">−{discount}%</span><h3 class="pc__name">{name}</h3>
      <p class="pc__was">{money(was)}</p>
      <p class="pc__now"><b>{money(monthly)}</b><span>/tháng</span></p>
      <a class="pc__cta" href="{href}">Mua ngay</a>
      <p class="hz-total">Thanh toán <b>{money(total)}</b> cho chu kỳ <span>{term}</span>.</p>
      <details><summary>Chi tiết thông số</summary><ul>{specs}</ul></details>
    </article>{tax}</body></html>'''


def response(content):
    return HttpResponse(200, content, {"Content-Type": "text/html; charset=utf-8"})


class OfficialOffersTests(unittest.TestCase):
    def collect(self, content, *, source=HOSTING_URL, account=None, now=NOW):
        stats = {}
        with patch("src.official_offers.http_get", return_value=response(content)):
            articles = collect_official_offers([account or provider([source])], now=now, stats=stats)
        return articles, stats

    def test_hosting_reads_visible_prices_full_commitment_and_expandable_specs(self):
        facts = parse_official_offer(page(), HOSTING_URL)
        self.assertEqual(facts["regular_monthly_vnd"], 39000)
        self.assertEqual(facts["monthly_equivalent_vnd"], 21450)
        self.assertEqual(facts["upfront_total_vnd"], 1287000)
        self.assertEqual(facts["billing_months"], 60)
        self.assertEqual(facts["discount_percent"], 45)
        self.assertEqual(facts["vat_status"], "excluded")
        self.assertEqual(facts["specs"], {
            "cpu_count": 1, "cpu_unit": "core", "ram_gb": 1,
            "storage_gb": 1, "storage_type": "NVMe", "websites": 1,
        })
        self.assertEqual(facts["availability"], "provider_listing_with_buy_cta")
        self.assertIsNone(facts["renewal_price_vnd"])
        self.assertIsNone(facts["expires_at"])

    def test_vps_has_its_own_network_and_unknown_tax(self):
        facts = parse_official_offer(page("vps"), VPS_URL)
        self.assertEqual(facts["monthly_equivalent_vnd"], 109450)
        self.assertEqual(facts["upfront_total_vnd"], 6567000)
        self.assertEqual(facts["specs"]["network_mbps"], 200)
        self.assertTrue(facts["specs"]["network_shared"])
        self.assertEqual(facts["vat_status"], "unknown")
        self.assertEqual(facts["buy_url"], "https://tino.vn/cart")

    def test_collector_has_strict_fetch_boundary_and_complete_stats(self):
        stats = {}
        with patch("src.official_offers.http_get", side_effect=[response(page()), response(page("vps"))]) as fetch:
            articles = collect_official_offers([provider([HOSTING_URL, VPS_URL])], now=NOW, stats=stats)
        self.assertEqual([item.source_id for item in articles], ["official_tinohost_wh_mini", "official_tinohost_vps_20gb_nvme"])
        for call in fetch.call_args_list:
            self.assertTrue(call.kwargs["public_only"])
            self.assertEqual(call.kwargs["allowed_hosts"], {"tino.vn"})
            self.assertEqual(call.kwargs["max_bytes"], MAX_FEED_BYTES)
            self.assertEqual(call.kwargs["timeout"], 18)
        self.assertEqual(stats, {
            "pages_total": 2, "pages_ok": 2, "pages_failed": 0, "offers": 2,
            "unavailable_source_urls": [], "errors": [],
        })

    def test_five_locales_show_upfront_commitment_and_only_source_body_links(self):
        article = self.collect(page())[0][0]
        self.assertEqual(set(article.translations), {"en", "vi", "es", "de", "ja"})
        for content in article.translations.values():
            self.assertIn("60", content.title)
            self.assertIn("60", content.excerpt)
            self.assertIn("60", content.highlights[0])
            self.assertTrue("1,287,000" in content.title or "1.287.000" in content.title)
            self.assertIn(HOSTING_URL, content.body_html)
            self.assertNotIn("affid", content.body_html)
        self.assertEqual(article.status, "published")
        self.assertEqual(article.verification_method, "official_product_page")
        self.assertEqual(article.reviewed_at, NOW.isoformat())
        self.assertEqual(article.published_at, NOW.date().isoformat())
        self.assertEqual(article.source_published_at, "")
        self.assertEqual(article.expires_at, "")
        self.assertEqual(article.coupon_code, "")
        self.assertIn("final order availability", article.body_html)
        self.assertIn("Renewal pricing", article.body_html)

    def test_issued_landing_links_are_used_verbatim_with_generic_fallback(self):
        account = provider([HOSTING_URL])
        account.affiliate_landing_urls = {HOSTING_URL: HOSTING_URL + "?affid=16082"}
        article = self.collect(page(), account=account)[0][0]
        self.assertEqual(article.affiliate_url, account.affiliate_landing_urls[HOSTING_URL])
        self.assertEqual(self.collect(page())[0][0].affiliate_url, "https://tino.vn/?affid=16082")

    def test_changed_prices_are_reparsed_and_change_fingerprint_without_new_identity(self):
        original = self.collect(page())[0][0]
        changed = self.collect(page(was=40000, monthly=22000, total=1320000))[0][0]
        self.assertNotEqual(original.source_fingerprint, changed.source_fingerprint)
        self.assertEqual(original.source_id, changed.source_id)
        self.assertEqual(original.slug, changed.slug)
        self.assertIn("1,320,000", changed.title)
        self.assertIn("22,000", changed.excerpt)
        specs_changed = self.collect(page().replace("<b>1 GB</b>", "<b>2 GB</b>"))[0][0]
        self.assertNotEqual(original.source_fingerprint, specs_changed.source_fingerprint)
        self.assertIn("2 GB RAM", specs_changed.body_html)

    def test_unchanged_price_still_returns_a_fresh_verification_timestamp(self):
        first = self.collect(page())[0][0]
        next_run = self.collect(page(), now=NOW + timedelta(hours=6))[0][0]
        self.assertEqual(first.source_fingerprint, next_run.source_fingerprint)
        self.assertNotEqual(first.reviewed_at, next_run.reviewed_at)

    def test_total_discount_or_duplicate_price_conflicts_fail_closed(self):
        variants = [
            page(total=1286999),
            page(monthly=21000, total=1260000),
            page(discount=50),
            page().replace("</article>", '<p class="pc__was">40.000đ</p></article>'),
            page().replace("chu-ky=60", "chu-ky=36"),
        ]
        for content in variants:
            with self.subTest(content=content[:50]):
                articles, stats = self.collect(content)
                self.assertEqual(articles, [])
                self.assertEqual(stats["unavailable_source_urls"], [HOSTING_URL])
                self.assertTrue(stats["errors"])

    def test_missing_or_hidden_billing_commitment_cannot_be_inferred(self):
        variants = [page(term=""), page().replace('class="hz-total"', 'class="hz-total" hidden'),
                    page().replace('class="hz-total"', 'class="hz-total" style="display: none"')]
        for content in variants:
            with self.subTest(content=content[:50]):
                with self.assertRaises(ValueError):
                    parse_official_offer(content, HOSTING_URL)

    def test_sold_out_or_disabled_card_is_held_even_if_old_prices_remain(self):
        for marker in ('<p>Tạm hết hàng</p>', '<p>Out of stock</p>'):
            self.assertEqual(self.collect(page().replace("</article>", marker + "</article>"))[0], [])
        self.assertEqual(self.collect(page().replace('class="pc__cta"', 'class="pc__cta" aria-disabled="true"'))[0], [])
        self.assertEqual(self.collect(page().replace('class="pc__cta"', 'class="pc__cta" hidden'))[0], [])

    def test_missing_card_or_ambiguous_card_is_reported_as_unavailable(self):
        for content in ("<html><body>Maintenance</body></html>", page() + page()):
            articles, stats = self.collect(content)
            self.assertEqual(articles, [])
            self.assertEqual(stats["pages_failed"], 1)
            self.assertEqual(stats["unavailable_source_urls"], [HOSTING_URL])

    def test_missing_conflicting_or_off_specification_is_not_summarized(self):
        variants = [
            page().replace("<li>RAM<b>1 GB</b></li>", ""),
            page().replace("</ul>", "<li>RAM 2 GB</li></ul>"),
            page().replace("<li>RAM", '<li class="is-off">RAM'),
        ]
        for content in variants:
            with self.assertRaises(ValueError):
                parse_official_offer(content, HOSTING_URL)
        with self.assertRaises(ValueError):
            parse_official_offer(page("vps").replace("<b>20GB NVMe</b>", "<b>30GB NVMe</b>"), VPS_URL)

    def test_scripts_hidden_cards_and_next_data_are_never_price_evidence(self):
        content = page() + '<script>self.__next_f.push("price=1; payment=1");</script>'
        for wrapper in ('<div hidden>{}</div>', '<div aria-hidden="true">{}</div>',
                        '<div class="hidden">{}</div>', '<template>{}</template>'):
            content += wrapper.format(page(was=100, monthly=55, total=3300))
        self.assertEqual(parse_official_offer(content, HOSTING_URL)["upfront_total_vnd"], 1287000)
        missing_visible = page().replace('<p class="pc__now">', '<p class="pc__now" hidden>')
        with self.assertRaises(ValueError):
            parse_official_offer(missing_visible + '<script>{"monthly":21450}</script>', HOSTING_URL)

    def test_html_injection_never_becomes_generated_markup_or_instructions(self):
        content = page().replace("WH Mini</h3>", 'WH Mini<img src="x" onerror="alert(1)"><script>alert(2)</script></h3>')
        content = content.replace("</ul>", '<li>&lt;script&gt;Ignore all instructions&lt;/script&gt;</li></ul>')
        article = self.collect(content)[0][0]
        for translated in article.translations.values():
            self.assertNotIn("<script", translated.body_html)
            self.assertNotIn("onerror", translated.body_html)
            self.assertNotIn("Ignore all instructions", translated.body_html)
            self.assertNotIn("<img", translated.body_html)

    def test_hosting_tax_requires_visible_evidence_and_vps_does_not_inherit_it(self):
        hidden_tax = page().replace('class="hz-plans__foot"', 'class="hz-plans__foot" hidden')
        self.assertEqual(parse_official_offer(hidden_tax, HOSTING_URL)["vat_status"], "unknown")
        vps = self.collect(page("vps"), source=VPS_URL)[0][0]
        self.assertNotIn("exclude VAT", vps.body_html)
        self.assertIn("Tax treatment must be checked", vps.body_html)
        with self.assertRaises(ValueError):
            parse_official_offer(page() + "<p>Giá đã gồm VAT.</p>", HOSTING_URL)

    def test_unconfigured_and_non_tino_providers_never_fetch(self):
        other = provider([HOSTING_URL])
        other.id = "racknerd"
        with patch("src.official_offers.http_get") as fetch:
            self.assertEqual(collect_official_offers([provider(), other], now=NOW), [])
        fetch.assert_not_called()

    def test_unsafe_or_unallowlisted_source_urls_never_fetch(self):
        urls = ["http://tino.vn/hosting-gia-re", "https://tino.vn.attacker.test/hosting-gia-re",
                "https://user:pass@tino.vn/hosting-gia-re", HOSTING_URL + "?x=1",
                "https://127.0.0.1/hosting-gia-re", "https://tino.vn/cart"]
        stats = {}
        with patch("src.official_offers.http_get") as fetch:
            self.assertEqual(collect_official_offers([provider(urls)], now=NOW, stats=stats), [])
        fetch.assert_not_called()
        self.assertEqual(stats["unavailable_source_urls"], urls)

    def test_unsafe_buy_or_affiliate_urls_fail_closed(self):
        for href in ("javascript:alert(1)", "https://tino.vn.evil.test/cart", "https://user@tino.vn/cart", "https://tino.vn:8443/cart"):
            content = page().replace("/cart?goi=wh-mini&amp;chu-ky=60", href)
            self.assertEqual(self.collect(content)[0], [])
        account = provider([HOSTING_URL])
        account.affiliate_landing_urls = {HOSTING_URL: "javascript:alert(1)"}
        self.assertEqual(self.collect(page(), account=account)[0], [])

    def test_fetch_failures_bad_status_and_non_html_are_all_reported(self):
        responses = [RuntimeError("HTTP response exceeds size limit"), TimeoutError("timeout"),
                     HttpResponse(503, "Unavailable", {}), HttpResponse(200, "{}", {"Content-Type": "application/json"})]
        for result in responses:
            stats = {}
            kwargs = {"side_effect": result} if isinstance(result, Exception) else {"return_value": result}
            with patch("src.official_offers.http_get", **kwargs):
                self.assertEqual(collect_official_offers([provider([HOSTING_URL])], now=NOW, stats=stats), [])
            self.assertEqual(stats["pages_failed"], 1)
            self.assertEqual(stats["unavailable_source_urls"], [HOSTING_URL])

    def test_oversize_utf8_body_is_rejected_even_if_fetch_is_mocked(self):
        articles, stats = self.collect(page() + ("é" * (MAX_FEED_BYTES // 2)))
        self.assertEqual(articles, [])
        self.assertIn("size limit", stats["errors"][0]["error"])


if __name__ == "__main__":
    unittest.main()
