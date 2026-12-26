import json
import shutil
import subprocess
import tempfile
import unittest
import xml.etree.ElementTree as ET
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlsplit

from src.config import Settings
from src.site_builder import SiteBuilder
from test_site_builder import article


class Document(HTMLParser):
    """Read observable links, metadata and elements from a generated document."""

    def __init__(self, source):
        super().__init__()
        self.nodes = []
        self.footer_links = []
        self.in_footer = False
        self.feed(source)

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        self.nodes.append({'tag': tag, 'attrs': attrs})
        if tag == 'footer':
            self.in_footer = True
        if self.in_footer and tag == 'a':
            self.footer_links.append(attrs.get('href', ''))

    def handle_endtag(self, tag):
        if tag == 'footer':
            self.in_footer = False

    def with_id(self, value):
        return next(n for n in self.nodes if n['attrs'].get('id') == value)


class InfoPageTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.settings = Settings(output_dir=self.root, site_name='VPSPromos',
                                 languages=['en', 'vi', 'es', 'de', 'ja'])
        self.items = [
            article(title='NVMe VPS offer'),
            article(source_id='hosting', slug='hosting-plan', category='Hosting', title='Hosting plan'),
            article(source_id='held', slug='held-plan', status='needs_review'),
        ]
        SiteBuilder(self.settings).build(self.items, {})

    def test_twenty_localized_information_pages_have_canonical_and_language_links(self):
        headings = {
            'en': ('About VPSPromos', 'Editorial & affiliate policy', 'Privacy', 'Contact & corrections'),
            'vi': ('Giới thiệu VPSPromos', 'Biên tập & tiếp thị liên kết', 'Quyền riêng tư', 'Liên hệ & đính chính'),
            'es': ('Acerca de VPSPromos', 'Política editorial y de afiliación', 'Privacidad', 'Contacto y correcciones'),
            'de': ('Über VPSPromos', 'Redaktion & Affiliate-Links', 'Datenschutz', 'Kontakt & Korrekturen'),
            'ja': ('VPSPromosについて', '編集・アフィリエイト方針', 'プライバシー', 'お問い合わせ・訂正'),
        }
        slugs = ['about', 'editorial-policy', 'privacy', 'contact']
        for lang, titles in headings.items():
            for slug, title in zip(slugs, titles):
                with self.subTest(lang=lang, page=slug):
                    source = (self.root / lang / f'{slug}.html').read_text()
                    parsed = Document(source)
                    self.assertEqual(lang, next(n['attrs']['lang'] for n in parsed.nodes if n['tag'] == 'html'))
                    self.assertIn(title, source.replace('&amp;', '&'))
                    self.assertNotIn('{site_name}', source)
                    self.assertNotIn('noindex', source)
                    canonical = [n['attrs']['href'] for n in parsed.nodes
                                 if n['tag'] == 'link' and n['attrs'].get('rel') == 'canonical']
                    self.assertEqual([f'https://vpspromos.com/{lang}/{slug}.html'], canonical)
                    alternates = {n['attrs']['hreflang']: n['attrs']['href'] for n in parsed.nodes
                                  if n['tag'] == 'link' and n['attrs'].get('hreflang')}
                    self.assertEqual(set(self.settings.languages) | {'x-default'}, set(alternates))
                    for target_lang in self.settings.languages:
                        self.assertEqual(f'https://vpspromos.com/{target_lang}/{slug}.html', alternates[target_lang])
                    self.assertEqual(f'https://vpspromos.com/en/{slug}.html', alternates['x-default'])
                    for node in parsed.nodes:
                        href = node['attrs'].get('href', '')
                        if node['tag'] == 'a' and href and not urlsplit(href).scheme:
                            if href.startswith('#'):
                                self.assertTrue(any(n['attrs'].get('id') == href[1:] for n in parsed.nodes),
                                                f'{lang}/{slug}: missing fragment target {href}')
                                continue
                            target = (self.root / lang / href).resolve()
                            self.assertTrue(target.is_file(), f'{lang}/{slug}: broken link {href}')

    def test_footer_links_resolve_from_root_articles_guides_and_every_language(self):
        expected_names = {'about.html', 'editorial-policy.html', 'privacy.html', 'contact.html'}
        for path in self.root.rglob('*.html'):
            with self.subTest(path=path.relative_to(self.root)):
                parsed = Document(path.read_text())
                self.assertTrue(parsed.footer_links)
                info_targets = {(path.parent / link).resolve() for link in parsed.footer_links
                                if Path(link).name in expected_names}
                locale = self.settings.default_lang if path.parent == self.root else path.relative_to(self.root).parts[0]
                self.assertEqual({self.root / locale / name for name in expected_names}, info_targets)
                self.assertTrue(all(target.is_file() for target in info_targets))

    def test_sitemap_includes_information_pages_and_excludes_held_content(self):
        xml = ET.fromstring((self.root / 'sitemap.xml').read_text())
        urls = {node.text for node in xml.findall('{*}url/{*}loc')}
        for lang in self.settings.languages:
            for slug in ['about', 'editorial-policy', 'privacy', 'contact']:
                self.assertIn(f'https://vpspromos.com/{lang}/{slug}.html', urls)
            self.assertIn(f'https://vpspromos.com/{lang}/posts/one-offer.html', urls)
            self.assertNotIn(f'https://vpspromos.com/{lang}/posts/held-plan.html', urls)
            held = (self.root / lang / 'posts/held-plan.html').read_text()
            self.assertIn('noindex,follow', held)
            self.assertNotIn('held-plan.html', (self.root / lang / 'index.html').read_text())
            self.assertNotIn('held-plan.html', (self.root / lang / 'feed.xml').read_text())
        for url in urls:
            local = self.root / urlsplit(url).path.lstrip('/')
            self.assertTrue(local.is_file() or (local / 'index.html').is_file(), url)

    def test_contact_is_public_github_channel_without_personal_contact_details(self):
        for lang in self.settings.languages:
            source = (self.root / lang / 'contact.html').read_text()
            parsed = Document(source)
            external = {n['attrs']['href'] for n in parsed.nodes if n['tag'] == 'a'
                        and urlsplit(n['attrs'].get('href', '')).scheme}
            self.assertEqual({'https://github.com/quocdi/hosting-deals/issues'}, external)
            self.assertNotIn('mailto:', source)
            self.assertNotIn('tel:', source)
            self.assertFalse(any(n['tag'] == 'form' for n in parsed.nodes))
        source = (self.root / 'en/contact.html').read_text()
        self.assertIn('public issue tracker', source)
        self.assertIn('Do not post passwords', source)
        privacy = (self.root / 'en/privacy.html').read_text()
        for detail in ['Search and category filtering run in your browser', 'clipboard', 'IP address',
                       'cookies or other tracking', 'Feedback there is public']:
            self.assertIn(detail, privacy)

    def test_search_labels_and_empty_state_are_localized(self):
        for lang in self.settings.languages:
            source = (self.root / lang / 'index.html').read_text()
            parsed = Document(source)
            search = parsed.with_id('searchInput')['attrs']
            self.assertTrue(search['aria-label'])
            self.assertNotIn('RackNerd', search['placeholder'])
            no_results = parsed.with_id('noResults')['attrs']
            self.assertEqual('polite', no_results['aria-live'])
            self.assertIn('hidden', no_results)
            self.assertEqual('button', parsed.with_id('resetFilters')['attrs']['type'])
            self.assertNotIn('Best Web Hosting', source)
            if lang != 'en':
                self.assertNotIn('No offers match your search and category.', source)
                self.assertNotIn('Clear search and show all offers', source)

    @unittest.skipUnless(shutil.which('node'), 'Node is needed to exercise the generated browser script')
    def test_generated_search_script_handles_no_matches_and_resets_query_and_category(self):
        # Feed the generated HTML elements to a small DOM adapter, then exercise
        # real user events against the generated script. No source-text checks.
        pages = {}
        for lang in self.settings.languages:
            pages[lang] = Document((self.root / lang / 'index.html').read_text()).nodes
        SiteBuilder(self.settings).build([], {})
        pages['empty'] = Document((self.root / 'index.html').read_text()).nodes
        payload = {'script': (self.root / 'assets/app.js').read_text(), 'pages': pages}
        script = r'''
const fs = require('node:fs');
const vm = require('node:vm');
const assert = require('node:assert/strict');
const payload = JSON.parse(fs.readFileSync(0, 'utf8'));
function mount(source) {
  const nodes = source.map(({tag, attrs}) => {
    const classes = new Set((attrs.class || '').split(' ').filter(Boolean));
    const handlers = {};
    return {
      tag, attrs, handlers, style: {}, value: '', textContent: '',
      hidden: Object.hasOwn(attrs, 'hidden'), focused: false,
      getAttribute(key) { return Object.hasOwn(attrs, key) ? attrs[key] : null; },
      setAttribute(key, value) { attrs[key] = String(value); },
      classList: {
        add(value) { classes.add(value); }, remove(value) { classes.delete(value); },
        contains(value) { return classes.has(value); },
        toggle(value, force) { force ? classes.add(value) : classes.delete(value); }
      },
      addEventListener(event, callback) { handlers[event] = callback; },
      emit(event) { assert.ok(handlers[event], 'Missing listener: ' + event); handlers[event]({target:this}); },
      focus() { this.focused = true; }
    };
  });
  const document = {
    body: nodes.find(n => n.tag === 'body'),
    getElementById(id) { return nodes.find(n => n.attrs.id === id) || null; },
    querySelectorAll(selector) {
      const [, klass, attr] = selector.match(/^\.([\w-]+)\[([\w-]+)\]$/);
      return nodes.filter(n => n.classList.contains(klass) && Object.hasOwn(n.attrs, attr));
    },
    addEventListener() {}
  };
  vm.runInNewContext(payload.script, {document, navigator:{}, setTimeout});
  return {document, nodes};
}
for (const [language, source] of Object.entries(payload.pages)) {
  const {document} = mount(source);
  const search = document.getElementById('searchInput');
  const notice = document.getElementById('noResults');
  const reset = document.getElementById('resetFilters');
  const count = document.getElementById('visibleCount');
  const cards = document.querySelectorAll('.card[data-cat]');
  const pills = document.querySelectorAll('.pill[data-cat]');
  const visible = () => cards.filter(card => card.style.display !== 'none');
  const hasCount = (n) => assert.ok(count.textContent.includes(' ' + n + ' '), count.textContent);
  assert.equal(notice.hidden, true, language);
  if (language === 'empty') {
    search.value = 'nothing'; search.emit('input');
    assert.equal(notice.hidden, true);
    reset.emit('click');
    assert.equal(visible().length, 0);
    hasCount(0);
    continue;
  }
  assert.equal(visible().length, 2, language);
  search.value = 'unmatched-query'; search.emit('input');
  assert.equal(visible().length, 0);
  assert.equal(notice.hidden, false);
  hasCount(0);
  search.value = ' NVME '; search.emit('input');
  assert.equal(visible().length, 1);
  assert.equal(notice.hidden, true);
  pills.find(p => p.attrs['data-cat'] === 'Hosting').emit('click');
  assert.equal(visible().length, 0);
  assert.equal(notice.hidden, false);
  reset.emit('click');
  assert.equal(search.value, '');
  assert.equal(search.focused, true);
  assert.equal(visible().length, 2);
  hasCount(2);
  assert.equal(notice.hidden, true);
  for (const pill of pills) {
    const selected = pill.attrs['data-cat'] === 'all';
    assert.equal(pill.classList.contains('active'), selected);
    assert.equal(pill.attrs['aria-pressed'], String(selected));
  }
}
'''
        result = subprocess.run(['node', '-e', script], input=json.dumps(payload),
                                text=True, capture_output=True, timeout=15)
        self.assertEqual(0, result.returncode, result.stderr)


if __name__ == '__main__':
    unittest.main()
