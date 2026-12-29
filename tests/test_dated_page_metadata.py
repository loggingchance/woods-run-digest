import copy
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
from dated_page_metadata import (START, check, load_previous, repair, replace_web_footer,
                                 render_tag, tags)
import sync_public_editorial


def set_field(page, field, value):
    for key, _, start, end in reversed(tags(page)):
        if key == field:
            page = page[:start] + render_tag(field, value) + page[end:]
    return page


def values(page):
    return {key: value for key, value, _, _ in tags(page)}


def fixture(day='2026-12-30'):
    from datetime import date
    from dated_page_metadata import display
    d = date.fromisoformat(day)
    shown = display(d)
    issue = {'date': day, 'displayDate': shown, 'url': '/' + day.replace('-', '/') + '/',
             'summary': 'Maple producers expand sugaring equipment; cedar nursery opens.',
             'socialText': 'social', 'cardTeaser': 'teaser', 'cardSubhead': 'subhead',
             'strikingText': 'observation'}
    title = f'Woods Run Digest — {shown}'
    head = (render_tag('title', title) + render_tag('description', issue['summary']) +
            render_tag('og:title', title) + render_tag('twitter:card', 'summary_large_image') +
            render_tag('og:image', f'https://woodsrun.forestenterprise.org/assets/cards/{day}.png'))
    body = (f'<article class="edition-wrap"><h1>{shown}</h1><article class="story">'
            '<h3>Maple producers expand sugaring equipment</h3>'
            '<p>A cedar nursery opens for spring planting.</p></article></article>')
    return issue, f'<html><head>{head}</head><body>{body}</body></html>'


class DatedPageMetadataTests(unittest.TestCase):
    def test_recent_published_issues_are_repairable_and_idempotent(self):
        issues = json.loads((ROOT / 'data/issues.json').read_text(encoding='utf-8'))
        checked = 0
        for issue in sorted(issues, key=lambda i: i['date'], reverse=True)[:10]:
            path = ROOT / issue['date'].replace('-', '/') / 'index.html'
            if not path.exists():
                continue
            with self.subTest(day=issue['date']):
                # Committed pages are editorial history. Normalize the fixture
                # rather than making tomorrow's preparation depend on old pages.
                page = path.read_text(encoding='utf-8')
                previous = load_previous(ROOT, issues, issue['date'])
                fixed = repair(page, issue, previous)
                self.assertEqual(check(fixed, issue, previous)[0], [])
                self.assertEqual(repair(fixed, issue, previous), fixed)
                self.assertEqual(page.split('</head>', 1)[-1], fixed.split('</head>', 1)[-1])
                checked += 1
        self.assertGreater(checked, 0)

    def test_detects_and_repairs_previous_day_metadata(self):
        old, _ = fixture('2026-12-29')
        old['summary'] = 'Ontario sawmills change ownership after winter shutdown.'
        issue, page = fixture()
        original = page
        for field in ('title', 'og:title'):
            page = set_field(page, field, 'Woods Run Digest — December 29, 2026')
        page = set_field(page, 'description', old['summary'])
        errors, _ = check(page, issue, [old])
        for field in ('title', 'og:title', 'description'):
            self.assertTrue(any(e.startswith(field + ':') for e in errors), errors)
        fixed = repair(page, issue, [old])
        self.assertEqual(check(fixed, issue, [old])[0], [])
        self.assertIn('Maple producers expand sugaring equipment', values(fixed)['title'])
        self.assertEqual(values(fixed)['description'], issue['summary'])
        self.assertEqual(original.split('</head>')[1], fixed.split('</head>')[1])

    def test_detects_unrelated_descriptions_with_correct_title(self):
        issue, page = fixture()
        page = set_field(page, 'description', 'Salmon migrate through coastal estuaries.')
        self.assertTrue(check(page, issue)[0])

    def test_allows_custom_paraphrases_and_dates_discussed_in_stories(self):
        issue, page = fixture()
        page = set_field(page, 'og:title', 'Maple & cedar: a busy season')
        page = set_field(page, 'description', 'Maple sugaring & cedar planting began December 21, 2026.')
        self.assertEqual(check(page, issue)[0], [])
        self.assertEqual(repair(page, issue), page)

    def test_detects_wrong_image_date_and_relative_images(self):
        issue, page = fixture()
        for image in ('/assets/cards/2026-12-30.png',
                      'https://woodsrun.forestenterprise.org/assets/cards/2026-12-29.png'):
            errors, _ = check(set_field(page, 'og:image', image), issue)
            self.assertTrue(any(e.startswith('og:image:') for e in errors))

    def test_wrong_body_date_is_not_hidden_by_repair(self):
        issue, page = fixture()
        other, _ = fixture('2026-12-31')
        self.assertTrue(check(page, other)[0])
        with self.assertRaises(ValueError):
            repair(page, other)

    def test_year_transition_and_missing_tags(self):
        issue, page = fixture('2027-01-01')
        page = set_field(page, 'title', 'Woods Run Digest — December 31, 2026')
        self.assertTrue(check(page, issue)[0])
        fixed = repair(page, issue)
        self.assertEqual(check(fixed, issue)[0], [])
        missing = fixed.replace(render_tag('description', issue['summary']), '')
        self.assertEqual(check(repair(missing, issue), issue)[0], [])

    def test_mirror_repairs_stale_metadata_without_blocking_delivery(self):
        issue, page = fixture()
        old, old_page = fixture('2026-12-29')
        stale = set_field(page, 'title', 'Woods Run Digest — December 29, 2026')
        stale = set_field(stale, 'description', 'Salmon migrate through coastal estuaries.')
        route = issue['url'] + 'index.html'
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / 'data').mkdir()
            (root / 'data/issues.json').write_text(json.dumps([old]))
            article = sync_public_editorial.BeautifulSoup(page, 'html.parser').select_one('article.edition-wrap')
            with patch.object(sync_public_editorial, 'validate', return_value=article):
                receipt = sync_public_editorial.sync(root, [copy.deepcopy(issue)], {route: stale}, issue['date'])
            saved = (root / route.lstrip('/')).read_text(encoding='utf-8')
            self.assertEqual(check(saved, issue)[0], [])
            self.assertTrue(receipt['metadata_repaired_in_mirror'])
            self.assertTrue(receipt['metadata_verified'])

    def test_secondary_check_failure_does_not_block_delivery(self):
        issue, page = fixture()
        route = issue['url'] + 'index.html'
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / 'data').mkdir()
            (root / 'data/issues.json').write_text('[]')
            article = sync_public_editorial.BeautifulSoup(page, 'html.parser').select_one('article.edition-wrap')
            with patch.object(sync_public_editorial, 'validate', return_value=article), \
                 patch('dated_page_metadata.check', side_effect=RuntimeError('unexpected markup')):
                receipt = sync_public_editorial.sync(root, [issue], {route: page}, issue['date'])
            self.assertFalse(receipt['metadata_verified'])
            self.assertEqual((root / route.lstrip('/')).read_text(encoding='utf-8'), page)

    def test_web_footer_preserves_tracking_and_editorial_article(self):
        issue, page = fixture()
        url = ('https://woods-run-counter.steve760060.chatgpt.site/go/wrd-ad/'
               'newsletter-footer?placement=2026-12-30-web')
        footer = (f'<p class="newsletter-service-footer"><a href="{url}">'
                  'Click here to setup a weekly custom email newsletter for your organization.</a></p>')
        page = page.replace('</body>', footer + '</body>')
        fixed = replace_web_footer(page, issue)
        self.assertIn('class="newsletter-service-card"', fixed)
        self.assertIn(url, fixed)
        self.assertNotIn('Click here to setup', fixed)
        self.assertEqual(replace_web_footer(fixed, issue), fixed)
        start = page.index('<article class="edition-wrap">')
        self.assertEqual(page[start:page.index('</article></article>')],
                         fixed[start:fixed.index('</article></article>')])


if __name__ == '__main__':
    unittest.main()
