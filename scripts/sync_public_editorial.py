#!/usr/bin/env python3
"""Mirror the current published Site, never research or invent another edition."""
import hashlib
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from urllib.request import Request, urlopen
from zoneinfo import ZoneInfo

from bs4 import BeautifulSoup
from book_rotation import resource_heading
from daily_resources import START as RESOURCE_START, validate_feature
from market_table import validate_market_table
from brandx_sponsor import validate_sponsor

ROOT = Path(__file__).resolve().parents[1]
SITE = 'https://woodsrun.forestenterprise.org'


def fetch(path):
    url = SITE + path
    with urlopen(Request(url, headers={'User-Agent': 'WoodsRunEditorialHandoff/1.0',
                                      'Cache-Control': 'no-cache'}), timeout=30) as response:
        if response.status != 200 or response.url.rstrip('/') != url.rstrip('/'):
            raise ValueError('Canonical public source unavailable or redirected')
        return response.read().decode('utf-8')


def validate(page, issue):
    day = datetime.fromisoformat(issue['date']).date()
    expected = day.strftime('%B') + f' {day.day}, {day.year}'
    if issue.get('displayDate') != expected or issue.get('url') != '/' + issue['date'].replace('-', '/') + '/':
        raise ValueError('Canonical metadata date or route mismatch')
    for field in ('summary', 'socialText', 'cardTeaser', 'cardSubhead', 'strikingText'):
        if not issue.get(field):
            raise ValueError('Missing canonical metadata: ' + field)
    soup = BeautifulSoup(page, 'html.parser')
    article = soup.select_one('article.edition-wrap')
    if not article or expected not in article.get_text(' ', strip=True):
        raise ValueError('Complete canonical dated edition not found')
    text = article.get_text(' ', strip=True)
    required_sections = ('Under the Radar',) if issue['date'] >= '2026-11-29' else ('Action Detector', 'Under the Radar')
    for section in required_sections:
        if section.lower() not in text.lower():
            raise ValueError('Canonical edition missing ' + section)
    if day >= datetime(2026, 10, 15).date():
        # Daily Sheet resources have their own canonical validator below. It
        # accepts both the historical kicker and the corrected h2/h3 format.
        if issue['date'] < RESOURCE_START:
            heading = resource_heading(day)
            promo_sections = []
            for section in article.find_all('section'):
                kicker = section.select_one('.section-kicker')
                if kicker and heading.lower() == kicker.get_text(' ', strip=True).lower():
                    promo_sections.append(section)
            if len(promo_sections) != 1:
                raise ValueError('Canonical edition must contain exactly one ' + heading + ' feature')
        numbers_section = None
        for section in article.find_all('section'):
            heading = section.find('h2')
            if heading and heading.get_text(' ', strip=True).lower() == 'by the numbers':
                numbers_section = section
                break
        if numbers_section:
            number_urls = {a.get('href') for a in numbers_section.find_all('a', href=True)}
            story_urls = {a.get('href') for story in article.select('article.story') for a in story.find_all('a', href=True)}
            if number_urls & story_urls:
                raise ValueError('By the Numbers duplicates source material developed again in stories')
    validate_market_table(article, issue['date'])
    validate_sponsor(article, issue['date'])
    if issue['date'] >= RESOURCE_START:
        validate_feature(article, issue)
    # Weekend profile editions place one substantive profile in a dedicated
    # section instead of wrapping it as article.story. Count that canonical
    # feature alongside the two ordinary stories without weakening weekday checks.
    stories = article.select('article.story')
    weekend_features = article.select('section.weekend-feature')
    profile_weekend = day.weekday() >= 5 and len(weekend_features) == 1
    minimum_stories = 2 if profile_weekend else 3
    if len(article.find_all('p')) < 10 or len(stories) < minimum_stories:
        raise ValueError('Canonical edition is incomplete')
    return article


def sync(root, metadata, pages, day):
    if not metadata or metadata[0].get('date') != day:
        raise ValueError('Site has not published the current Denver edition')
    issue = metadata[0]
    article = validate(pages[issue['url'] + 'index.html'], issue)
    current = json.loads((root / 'data/issues.json').read_text())
    # Preserve every historical record while adopting only the current authoritative one.
    records = [issue] + [i for i in current if i['date'] != day]
    metadata_errors = []
    metadata_repaired = False
    dated_route = issue['url'] + 'index.html'
    dated_page = pages[dated_route]
    # Earlier fixtures and archived editions may not contain a complete head.
    # The canonical Site remains authoritative; repair only sharing metadata in
    # this mirror and never stop morning delivery for a cosmetic mismatch.
    if day >= '2026-12-29' and re.search(r'<head\b', dated_page, flags=re.I):
        try:
            from dated_page_metadata import check, load_previous, repair
            previous = load_previous(root, current, day)
            metadata_errors, _ = check(dated_page, issue, previous)
            if metadata_errors:
                for message in metadata_errors:
                    print(f'WARNING: {day} sharing metadata: {message}', file=sys.stderr)
                repaired = repair(dated_page, issue, previous)
                remaining, _ = check(repaired, issue, previous)
                pages = dict(pages)
                pages[dated_route] = repaired
                metadata_repaired = repaired != dated_page
                metadata_errors = remaining
        except Exception as exc:
            # Preserve the existing delivery path if this secondary check fails.
            metadata_errors = [f'Metadata check could not complete: {exc}']
            print(f'WARNING: {day} {metadata_errors[0]}', file=sys.stderr)
    for route, page in pages.items():
        destination = root / route.lstrip('/')
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_text(page, encoding='utf-8')
    (root / 'data/issues.json').write_text(json.dumps(records, ensure_ascii=False, indent=2) + '\n')
    receipt = {'date': day, 'checked_at': datetime.now(timezone.utc).isoformat(),
               'canonical_url': SITE + issue['url'], 'metadata_verified': True,
               'article_sha256': hashlib.sha256(str(article).encode()).hexdigest(),
               'source_links': [a['href'] for a in article.find_all('a', href=True)],
               'headlines': [h.get_text(' ', strip=True) for h in article.find_all('h3')],
               'publication_attempted': False}
    if metadata_repaired or metadata_errors:
        receipt['metadata_verified'] = not metadata_errors
        if metadata_repaired:
            receipt['metadata_repaired_in_mirror'] = True
        if metadata_errors:
            receipt['metadata_errors'] = metadata_errors
    path = root / 'data/editorial-handoff' / (day + '.json')
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + '\n')
    return receipt


def main():
    day = datetime.now(ZoneInfo('America/Denver')).date().isoformat()
    metadata = json.loads(fetch('/data/issues.json'))
    route = '/' + day.replace('-', '/') + '/'
    pages = {route + 'index.html': fetch(route), 'index.html': fetch('/'),
             'archive/index.html': fetch('/archive/'), 'sitemap.xml': fetch('/sitemap.xml')}
    print('EDITORIAL_HANDOFF_READY ' + json.dumps(sync(ROOT, metadata, pages, day)))


if __name__ == '__main__':
    main()
