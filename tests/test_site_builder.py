import json
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

from src.config import Settings
from src.models import PublishedArticle, Provider
from src.safety import affiliate_ready, canonical_url, safe_url, sanitize_html
from src.site_builder import SiteBuilder


def article(**kwargs):
    fields = dict(source_id='source-1', slug='one-offer', provider_id='vendor', provider_name='Vendor',
                  region='Global', badge_color='#2563eb', category='VPS', coupon_code='SALE25',
                  affiliate_url='https://merchant.example.com/?aff=123', source_url='https://source.example.com/offer',
                  published_at='2026-12-06', source_published_at='2026-12-05', title='Vendor VPS offer',
                  meta_description='Source announcement', discount_label='25% OFF', excerpt='Original source',
                  body_html='<p>Details <a href="https://merchant.example.com/?aff=123">Offer</a></p>',
                  source_fingerprint='abc')
    fields.update(kwargs)
    return PublishedArticle(**fields)


class SiteTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.settings = Settings(output_dir=self.root, languages=['en', 'vi', 'es', 'de', 'ja'])

    def tearDown(self):
        self.temp.cleanup()

    def build(self, items):
        SiteBuilder(self.settings).build(items, {})

    def test_five_languages_sources_and_disclosure(self):
        self.build([article()])
        for lang in self.settings.languages:
            page = (self.root / lang / 'posts/one-offer.html').read_text()
            self.assertIn('https://source.example.com/offer', page)
            self.assertIn('2026-12-05', page)
            self.assertIn('nofollow sponsored noopener', page)
            self.assertIn('SALE25', page)
            self.assertNotIn('name="robots" content="noindex', page)
        self.assertIn('liên kết tiếp thị', (self.root / 'vi/posts/one-offer.html').read_text())

    def test_expired_or_review_items_cannot_activate_affiliate_or_copy_coupon(self):
        for status in ['expired', 'needs_review']:
            self.build([article(status=status)])
            page = (self.root / 'en/posts/one-offer.html').read_text()
            home = (self.root / 'index.html').read_text()
            self.assertNotIn('href="https://merchant.example.com/', page)
            self.assertNotIn('data-copy="SALE25"', page)
            self.assertNotIn('data-copy="SALE25"', home)
            self.assertNotIn('posts/one-offer.html', home)
            self.assertIn('No current offers are available.', home)
            self.assertIn('noindex,follow', page)
            self.assertIn('Read original source', page)
            feed = ET.fromstring((self.root / 'feed.xml').read_text())
            self.assertEqual([], feed.findall('./channel/item'))
            self.assertNotIn('one-offer.html', (self.root / 'sitemap.xml').read_text())

    def test_homepage_counts_only_current_offers_and_keeps_held_urls(self):
        self.build([
            article(),
            article(source_id='held', slug='held-offer', title='Unverified old price', status='needs_review'),
            article(source_id='ended', slug='ended-offer', title='Expired promotion', status='expired'),
        ])
        for relative in ['index.html', 'en/index.html', 'vi/index.html']:
            page = (self.root / relative).read_text()
            self.assertIn('one-offer.html', page)
            self.assertNotIn('held-offer.html', page)
            self.assertNotIn('ended-offer.html', page)
        self.assertIn('Showing 1 deal\n', (self.root / 'index.html').read_text())
        self.assertIn('noindex,follow', (self.root / 'en/posts/held-offer.html').read_text())
        self.assertIn('noindex,follow', (self.root / 'en/posts/ended-offer.html').read_text())

    def test_favicon_custom_404_rss_pubdate_and_orphan_post_cleanup(self):
        orphan = self.root / 'en/posts/removed-stale-slug.html'
        orphan.parent.mkdir(parents=True, exist_ok=True)
        orphan.write_text('stale', encoding='utf-8')
        self.build([article(), article(source_id='s2', slug='second-offer', category='Cloud', title='Second offer')])
        self.assertFalse(orphan.exists())
        ico = (self.root / 'favicon.ico').read_bytes()
        self.assertTrue(ico.startswith(b'\x00\x00\x01\x00\x01\x00'))
        self.assertIn(b'\x89PNG\r\n\x1a\n', ico)
        self.assertIn('<svg', (self.root / 'assets/favicon.svg').read_text())
        not_found = (self.root / '404.html').read_text()
        self.assertIn('noindex,follow', not_found)
        self.assertIn('<base href="/">', not_found)
        self.assertIn('vi/index.html', not_found)
        self.assertIn('Showing 2 deals', (self.root / 'index.html').read_text())
        feed = ET.fromstring((self.root / 'en/feed.xml').read_text())
        self.assertTrue(feed.find('./channel/item/pubDate') is not None)

    def test_mobile_css_prevents_table_overflow_and_shrinks_header(self):
        self.build([article()])
        css = (self.root / 'assets/style.css').read_text()
        self.assertIn('.article-main {\n  min-width: 0;', css)
        self.assertIn('.sidebar-card {\n  min-width: 0;', css)
        self.assertIn('.article-wrap { grid-template-columns: minmax(0, 1fr);', css)
        self.assertIn('.sidebar-card { position: static; top: auto; }', css)
        self.assertIn('.topbar { position: static; }', css)
        self.assertIn('.search-bar span { display: none; }', css)
        self.assertIn('style.css?v=7', (self.root / 'index.html').read_text())
        self.assertIn('style.css?v=7', (self.root / 'en/posts/one-offer.html').read_text())

    def test_verified_offer_shows_check_time_and_real_deadline_without_inventing_source_date(self):
        self.build([article(source_published_at='', reviewed_at='2026-12-07T14:35:00+07:00',
                            updated_at='2026-12-07T07:35:00Z', expires_at='2026-12-31T23:59:00+07:00')])
        page = (self.root / 'en/posts/one-offer.html').read_text()
        self.assertIn('Last checked: 2026-12-07 07:35 UTC', page)
        self.assertIn('Offer ends: 2026-12-31 16:59 UTC', page)
        self.assertNotIn('Source published: Not recorded', page)
        self.assertIn('Updated: 2026-12-07', page)
        self.assertIn('<lastmod>2026-12-07</lastmod>', (self.root / 'sitemap.xml').read_text())

    def test_disabled_merchant_affiliate_is_not_reintroduced_by_optional_guides(self):
        provider = Provider(id='racknerd', name='RackNerd', category='VPS', badge_color='#2563eb',
                            feeds=[], affiliate_url='https://my.racknerd.com/aff.php?aff=22828')
        provider.affiliate_enabled = False
        self.settings.enable_editorial_guides = True
        SiteBuilder(self.settings).build([], {'racknerd': provider})
        self.assertEqual(provider.affiliate_url, 'https://my.racknerd.com/aff.php?aff=22828')
        for path in self.root.rglob('*.html'):
            self.assertNotIn('aff=22828', path.read_text(), str(path))

    def test_rendered_untrusted_html_urls_css_and_jsonld_cannot_execute(self):
        self.build([article(title='</script><script>alert(1)</script>',
                            body_html='<script>alert(1)</script><img src=x onerror=alert(1)><p onclick="bad()">Safe</p><a href="javascript:bad()">Link</a>',
                            badge_color='red;background:url(javascript:bad())', affiliate_url='javascript:bad()')])
        page = (self.root / 'en/posts/one-offer.html').read_text()
        self.assertNotIn('<script>alert(1)</script>', page)
        self.assertNotIn('onclick=', page)
        self.assertNotIn('onerror=', page)
        self.assertNotIn('href="javascript:', page)
        self.assertNotIn('background:url(', page)
        self.assertIn('<p>Safe</p>', page)
        raw = page.split('<script type="application/ld+json">', 1)[1].split('</script>', 1)[0]
        self.assertEqual('</script><script>alert(1)</script>', json.loads(raw)['headline'])

    def test_reviewed_editorial_price_tables_are_opt_in_and_old_routes_remain(self):
        self.build([article(coupon_code='')])
        index = (self.root / 'index.html').read_text()
        self.assertNotIn('WIN-30OFF', index)
        self.assertNotIn('From $11/yr', index)
        archived = self.root / 'en/guides/best-cheap-vps.html'
        self.assertTrue(archived.exists())
        self.assertIn('noindex,follow', archived.read_text())
        self.assertNotIn('WIN-30OFF', archived.read_text())

    def test_missing_coupon_has_no_empty_box_or_automatic_discount_claim(self):
        self.build([article(coupon_code='')])
        for relative in ['index.html', 'en/index.html', 'en/posts/one-offer.html']:
            page = (self.root / relative).read_text()
            self.assertNotIn('class="coupon-row"', page)
            self.assertNotIn('data-copy=', page)
            self.assertNotIn('Auto-applied', page)
            self.assertNotIn('No code needed', page)

    def test_affiliate_notice_is_near_published_offer_links_only(self):
        for status, affiliate, expected in [
            ('published', 'https://merchant.example.com/?aff=123', True),
            ('published', '', False),
            ('published', 'https://merchant.example.com/?ref=THAY_MA_CUA_BAN', False),
            ('needs_review', 'https://merchant.example.com/?aff=123', False),
            ('expired', 'https://merchant.example.com/?aff=123', False),
        ]:
            with self.subTest(status=status, affiliate=affiliate):
                self.build([article(status=status, affiliate_url=affiliate)])
                for relative in ['index.html', 'en/index.html', 'en/posts/one-offer.html']:
                    page = (self.root / relative).read_text()
                    self.assertEqual(expected, 'class="affiliate-notice"' in page)
                    if expected:
                        notice = page.split('class="affiliate-notice"', 1)[1].split('</p>', 1)[0]
                        self.assertIn('editorial-policy.html', notice)
                        self.assertIn('eligible purchase', notice)
                        self.assertLess(page.index('class="affiliate-notice"'),
                                        page.index('href="https://merchant.example.com/?aff=123"'))

    def test_article_author_uses_brand_and_real_about_page_in_all_languages(self):
        self.settings.site_name = 'VPSPromos'
        self.build([article()])
        for lang in self.settings.languages:
            page = (self.root / lang / 'posts/one-offer.html').read_text()
            raw = page.split('<script type="application/ld+json">', 1)[1].split('</script>', 1)[0]
            author = json.loads(raw)['author']
            self.assertEqual('Organization', author['@type'])
            self.assertEqual('VPSPromos', author['name'])
            self.assertEqual(f'https://vpspromos.com/{lang}/about.html', author['url'])

    def test_placeholder_affiliate_never_appears_in_published_html(self):
        self.build([article(affiliate_url='https://merchant.example.com/?ref=THAY_MA_CUA_BAN')])
        for path in self.root.rglob('*.html'):
            self.assertNotIn('THAY_MA_CUA_BAN', path.read_text())


class SafetyTests(unittest.TestCase):
    def test_scheme_numeric_hosts_and_nondefault_ports_rejected(self):
        for url in ['javascript:alert(1)', 'data:text/html,x', '//example.com', 'https://user:secret@example.com/',
                    'http://127.1/', 'http://0177.0.0.1/', 'http://0x7f000001/', 'https://localhost/',
                    'https://example.com:80/path', 'http://example.com:443/path', 'https://example.com\\@evil.com/']:
            self.assertEqual('', safe_url(url), url)
        self.assertTrue(safe_url('https://example.com:443/path?a=1'))
        self.assertFalse(affiliate_ready('https://example.com/?id=YOUR_ID'))

    def test_canonicalization_preserves_product_and_drops_tracking(self):
        self.assertEqual(canonical_url('https://www.example.com/item/?pid=1&utm_source=x#top'),
                         canonical_url('https://example.com/item?pid=1'))
        self.assertNotEqual(canonical_url('https://example.com/item?pid=1'), canonical_url('https://example.com/item?pid=2'))

    def test_legacy_body_can_keep_text_without_clickable_affiliate(self):
        html = sanitize_html('<p>Details <a href="https://example.com/?aff=123">Shop</a></p>', allow_links=False)
        self.assertIn('Shop', html)
        self.assertNotIn('href=', html)
        self.assertNotIn('<script', sanitize_html('<svg><script>alert(1)</script></svg><p>Text</p>'))


if __name__ == '__main__':
    unittest.main()
