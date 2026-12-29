#!/usr/bin/env python3
"""Build and check dated-page sharing metadata from that same edition.

Standalone so the canonical Site writer can copy this file. No network access.
"""
from __future__ import annotations

import argparse
import html
import json
import re
import sys
from datetime import date
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
SITE = 'https://woodsrun.forestenterprise.org'
START = '2026-12-29'
MONTHS = ('January February March April May June July August September '
          'October November December').split()
FULL_DATE = re.compile(r'\b(' + '|'.join(MONTHS) + r')\s+(\d{1,2}),?\s+(\d{4})\b', re.I)
ISO_DATE = re.compile(r'\b(\d{4})-(\d{2})-(\d{2})\b')
HEAD = re.compile(r'<head\b[^>]*>.*?</head\s*>', re.I | re.S)
TAG = re.compile(r'<title\b[^>]*>.*?</title\s*>|<meta\b(?:[^>"\']|"[^"]*"|\'[^\']*\')*>', re.I | re.S)

TITLES = ('title', 'og:title', 'twitter:title')
DESCRIPTIONS = ('description', 'og:description', 'twitter:description')
IMAGES = ('og:image', 'twitter:image')
ALTS = ('og:image:alt', 'twitter:image:alt')
REQUIRED = ('title', 'description', 'og:title')

STOP = set(('the a an and or of to in on for with by at as is are was were be been it its '
            'this that these those from into after before about over under more most new news '
            'woods wood run digest today daily forest forests forestry gets get has have had '
            'will their his her they them than then also not but its who what when where which '
            'january february march april may june july august september october november december').split())


def clean(value):
    return re.sub(r'\s+', ' ', str(value or '')).strip()


def normalize(value):
    return clean(value).casefold().replace('’', "'").replace('‘', "'")


def words(value):
    return {w[:5] for w in re.findall(r"[^\W_]+", normalize(value))
            if len(w) > 2 and w not in STOP and not w.isdigit()}


def issue_date(issue):
    return date.fromisoformat(issue['date'])


def display(day):
    return f'{MONTHS[day.month - 1]} {day.day}, {day.year}'


class BodyParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.article_depth = 0
        self.story_depth = 0
        self.capture = []
        self.body = []
        self.h1 = []
        self.headings = []
        self.current = None
        self.skip = 0

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        classes = (attrs.get('class') or '').split()
        if tag == 'article':
            if self.article_depth:
                self.article_depth += 1
            elif 'edition-wrap' in classes:
                self.article_depth = 1
            if self.story_depth:
                self.story_depth += 1
            elif self.article_depth and 'story' in classes:
                self.story_depth = 1
        if not self.article_depth:
            return
        if tag in ('script', 'style'):
            self.skip += 1
        if tag in ('h1', 'h3') and self.current is None:
            self.current = [tag, [], bool(self.story_depth)]

    def handle_endtag(self, tag):
        if not self.article_depth:
            return
        if tag in ('script', 'style') and self.skip:
            self.skip -= 1
        if self.current and tag == self.current[0]:
            text = clean(''.join(self.current[1]))
            if tag == 'h1':
                self.h1.append(text)
            elif text:
                self.headings.append((text, self.current[2]))
            self.current = None
        if tag == 'article':
            self.article_depth -= 1
        if tag == 'article' and self.story_depth:
            self.story_depth -= 1

    def handle_data(self, data):
        if self.article_depth and not self.skip:
            self.body.append(data + ' ')
            if self.current is not None:
                self.current[1].append(data)


class TagParser(HTMLParser):
    def __init__(self, text):
        super().__init__(convert_charrefs=True)
        self.key = None
        self.value = ''
        self.feed(text)

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == 'title':
            self.key = 'title'
        elif tag == 'meta':
            self.key = a.get('property') or a.get('name')
            self.value = a.get('content') or ''


def tags(page):
    head = HEAD.search(page)
    result = []
    if not head:
        return result
    for m in TAG.finditer(page, head.start(), head.end()):
        raw = m.group(0)
        parser = TagParser(raw)
        if parser.key == 'title':
            inner = re.sub(r'^<title\b[^>]*>|</title\s*>$', '', raw, flags=re.I)
            value = html.unescape(inner)
        else:
            value = parser.value
        if parser.key:
            result.append((parser.key, clean(value), m.start(), m.end()))
    return result


def body_info(page):
    parser = BodyParser()
    parser.feed(page)
    parser.close()
    lead = next((h for h, story in parser.headings if story), '')
    if not lead:
        lead = next((h for h, _ in parser.headings), '')
    return clean(''.join(parser.body)), parser.h1, lead


def foreign_dates(value, day):
    found = []
    for m in FULL_DATE.finditer(value):
        month = next(i + 1 for i, name in enumerate(MONTHS) if name.lower() == m.group(1).lower())
        found.append((int(m.group(3)), month, int(m.group(2)), m.group(0)))
    for m in ISO_DATE.finditer(value):
        found.append((int(m.group(1)), int(m.group(2)), int(m.group(3)), m.group(0)))
    return [raw for y, mo, d, raw in found if (y, mo, d) != (day.year, day.month, day.day)]


def identity_errors(page, issue):
    day = issue_date(issue)
    errors = []
    body, h1, _ = body_info(page)
    expected = display(day)
    if issue.get('displayDate') not in (None, '', expected):
        errors.append('Issue display date differs from ' + issue['date'])
    if issue.get('url') != '/' + day.isoformat().replace('-', '/') + '/':
        errors.append('Issue route differs from ' + issue['date'])
    if not body:
        errors.append('Edition body not found')
    elif h1:
        # The daily edition's date is its main heading. Accept a special-edition
        # h1 only when a separate dated heading is also present.
        if expected not in h1:
            errors.append('Edition body heading differs from ' + expected)
    elif expected not in body:
        errors.append('Edition body differs from ' + expected)
    return errors


def check(page, issue, previous=()):
    """Return field-specific errors. Custom wording is allowed when it fits."""
    errors = identity_errors(page, issue)
    findings = []
    day = issue_date(issue)
    body, _, _ = body_info(page)
    body_words = words(body)
    summary = clean(issue.get('summary'))
    entries = tags(page)
    values = {}
    for key, value, _, _ in entries:
        values.setdefault(key, []).append(value)

    others_desc, others_titles = set(), set()
    for other in previous:
        if other.get('date') == issue['date']:
            continue
        for field in ('summary', 'description'):
            if clean(other.get(field)):
                others_desc.add(normalize(other[field]))
        for field in ('title', 'ogTitle'):
            if clean(other.get(field)):
                others_titles.add(normalize(other[field]))

    def add(field, message):
        findings.append((field, f'{field}: {message}'))

    for field in REQUIRED + tuple(f for f in TITLES + DESCRIPTIONS + IMAGES + ALTS if f not in REQUIRED):
        if field not in values:
            if field in REQUIRED:
                add(field, 'missing')
            continue
        for value in values[field]:
            if not value:
                # Empty optional image alternatives may be intentional.
                if field not in ALTS:
                    add(field, 'empty')
                continue
            if field in IMAGES:
                u = urlsplit(value)
                if u.scheme not in ('http', 'https') or not u.netloc:
                    add(field, 'image URL must be absolute')
                card = re.search(r'/assets/cards/(\d{4}-\d{2}-\d{2})\.[A-Za-z0-9]+$', u.path)
                if card and card.group(1) != day.isoformat():
                    add(field, 'image belongs to ' + card.group(1))
                continue
            if field in TITLES + ALTS:
                wrong = foreign_dates(value, day)
                if wrong:
                    add(field, f'contains {wrong[0]}, expected {display(day)}')
                    continue
            if field in DESCRIPTIONS:
                if normalize(value) in others_desc and normalize(value) != normalize(summary):
                    add(field, "repeats another edition's description")
                    continue
                # Descriptions may discuss events on other dates. Only treat an
                # edition label such as "Woods Run Digest — December 28, 2026"
                # as a conflicting publication date.
                for label in re.finditer(r'Woods Run Digest\s*(?:[—–|:-]|for)\s*(' + FULL_DATE.pattern + r')', value, re.I):
                    wrong = foreign_dates(label.group(1), day)
                    if wrong:
                        add(field, f'labels the edition as {wrong[0]}, expected {display(day)}')
                content = words(value)
                if body and content and not (content & body_words) and normalize(value) != normalize(summary):
                    add(field, 'does not relate to this edition\'s body')
            if field in TITLES:
                content = words(FULL_DATE.sub('', value))
                if (normalize(value) in others_titles and body and content
                        and not (content & body_words)):
                    add(field, "repeats another edition's title")
                elif (normalize(value) in others_titles and body and content
                      and len(content & body_words) / len(content) < 0.25):
                    add(field, "repeats another edition's title")
                elif body and len(content) >= 3 and not (content & body_words):
                    add(field, "does not relate to this edition's body")

    card = values.get('twitter:card')
    if card is not None and any(v not in ('summary', 'summary_large_image', 'app', 'player') for v in card):
        add('twitter:card', 'unrecognized Twitter card type')

    # The same-day issue record itself must describe the rendered body.
    if summary and body:
        content = words(summary)
        if content and not (content & body_words):
            add('summary', "issue summary does not relate to this edition's body")
    return errors + [message for _, message in findings], findings


def expected_metadata(page, issue):
    errors = identity_errors(page, issue)
    if errors:
        raise ValueError('; '.join(errors))
    day = issue_date(issue)
    body, _, lead = body_info(page)
    shown = display(day)
    summary = clean(issue.get('summary'))
    if summary:
        content = words(summary)
        if content and not (content & words(body)):
            summary = ''
    if not summary and lead:
        others = [h for h, story in _story_headings(page) if h != lead][:2]
        summary = '; '.join([lead] + others) + '.'
    if not summary:
        raise ValueError('No same-date summary or story headline available')
    title = f'{lead} — Woods Run Digest' if lead else f'Woods Run Digest — {shown}'
    if lead:
        title += f' — {shown}'
    image = f'{SITE}/assets/cards/{day.isoformat()}.png'
    return {
        'title': title,
        'description': summary,
        'og:title': title,
        'og:description': summary,
        'twitter:title': title,
        'twitter:description': summary,
        'og:image': image,
        'twitter:image': image,
        'og:image:alt': f'Woods Run Digest — {lead} — {shown}' if lead else f'Woods Run Digest daily card for {day.isoformat()}',
        'twitter:image:alt': f'Woods Run Digest daily card for {day.isoformat()}',
        'twitter:card': 'summary_large_image',
    }


def _story_headings(page):
    parser = BodyParser()
    parser.feed(page)
    parser.close()
    return parser.headings


def render_tag(field, value):
    escaped = html.escape(value, quote=True)
    if field == 'title':
        return '<title>' + html.escape(value, quote=False) + '</title>'
    attr = 'property' if field.startswith('og:') else 'name'
    return f'<meta {attr}="{field}" content="{escaped}">'


def repair(page, issue, previous=()):
    """Replace only mismatched metadata; preserve valid custom sharing text."""
    errors, findings = check(page, issue, previous)
    identity = identity_errors(page, issue)
    if identity:
        raise ValueError('; '.join(identity))
    if not errors:
        return page
    if not HEAD.search(page):
        raise ValueError('Page has no HTML head')
    if any(field == 'summary' for field, _ in findings):
        # Do not publish an unrelated summary. Fall back to this body's headlines.
        issue = dict(issue, summary='')
    expected = expected_metadata(page, issue)
    bad = {field for field, _ in findings if field in expected}

    # Keep social previews consistent with a repaired primary field when the
    # corresponding companion carries the same stale text.
    entries = tags(page)
    original = {}
    for key, value, _, _ in entries:
        original.setdefault(key, value)
    for primary, companions in (('title', ('og:title', 'twitter:title')),
                                ('description', ('og:description', 'twitter:description'))):
        if primary in bad and original.get(primary):
            for companion in companions:
                if original.get(companion) == original.get(primary):
                    bad.add(companion)

    out = page
    for key, value, start, end in reversed(entries):
        if key in bad:
            out = out[:start] + render_tag(key, expected[key]) + out[end:]
    additions = ''.join(render_tag(k, expected[k]) for k in REQUIRED if k in bad and k not in original)
    if additions:
        out = re.sub(r'</head\s*>', lambda m: additions + m.group(0), out, count=1, flags=re.I)
    return out


WEB_CARD_TEMPLATE = '<table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" class="newsletter-service-card" style="width:100%;margin:24px 0 20px;border-collapse:separate;"><tr><td bgcolor="#1f3b2b" align="center" style="background-color:#1f3b2b;border:1px solid #1f3b2b;border-top:4px solid #b49757;border-radius:8px;padding:22px 16px 24px;"><p style="margin:0 0 8px;font-family:Arial,Helvetica,sans-serif;font-size:12px;line-height:16px;font-weight:bold;letter-spacing:1px;color:#e3c98a;text-align:center;">CUSTOM NEWSLETTERS FOR ORGANIZATIONS</p><h2 style="margin:0 0 10px;font-family:Georgia,Times New Roman,serif;font-size:21px;line-height:27px;font-weight:bold;color:#ffffff;text-align:center;">Want a weekly newsletter for your organization?</h2><p style="margin:0 0 18px;font-family:Arial,Helvetica,sans-serif;font-size:15px;line-height:22px;color:#f2eee5;text-align:center;">The Forest Business School researches, writes, and sends a weekly briefing in your organization&#39;s voice.</p><table role="presentation" cellpadding="0" cellspacing="0" border="0" align="center" style="margin:0 auto;border-collapse:separate;"><tr><td bgcolor="#b49757" align="center" style="background-color:#b49757;border-radius:6px;"><a href="{url}" style="display:inline-block;padding:13px 8px;font-family:Arial,Helvetica,sans-serif;font-size:13px;line-height:20px;font-weight:bold;color:#1f3b2b;text-align:center;text-decoration:none;white-space:nowrap;border-radius:6px;">Explore the newsletter service &rarr;</a></td></tr></table></td></tr></table>'
LEGACY_FOOTER_TEXT = 'Click here to setup a weekly custom email newsletter for your organization.'


def replace_web_footer(page, issue):
    """Replace the known legacy footer without touching the editorial article."""
    day = issue_date(issue)
    if day.isoformat() < '2026-12-23':
        return page
    url = ('https://woods-run-counter.steve760060.chatgpt.site/go/wrd-ad/'
           f'newsletter-footer?placement={day.isoformat()}-web')
    pattern = re.compile(r'<p\b[^>]*class="newsletter-service-footer"[^>]*>.*?</p\s*>', re.I | re.S)
    matches = list(pattern.finditer(page))
    if len(matches) != 1 or 'class="newsletter-service-card"' in page:
        return page
    m = matches[0]
    old = m.group(0)
    text = clean(html.unescape(re.sub(r'<[^>]+>', '', old)))
    links = re.findall(r'<a\b[^>]*\bhref="([^"]*)"', old, flags=re.I)
    if text != LEGACY_FOOTER_TEXT or len(links) != 1:
        return page
    href = html.unescape(links[0])
    if href != url:
        return page
    # Only replace the separate footer outside the canonical editorial article.
    article = re.search(r'<article\b[^>]*class="edition-wrap"[^>]*>', page, flags=re.I)
    if article:
        depth = 0
        end = None
        for t in re.finditer(r'</?article\b[^>]*>', page[article.start():], flags=re.I):
            depth += -1 if t.group(0).startswith('</') else 1
            if depth == 0:
                end = article.start() + t.end()
                break
        if end is None or m.start() < end:
            return page
    card = WEB_CARD_TEMPLATE.replace('{url}', html.escape(href, quote=True))
    return page[:m.start()] + card + page[m.end():]


def load_previous(root, issues, exclude):
    """Collect earlier summaries and titles for detecting copied metadata."""
    previous = []
    recent = sorted((i for i in issues if i.get('date') and i['date'] < exclude),
                    key=lambda i: i['date'], reverse=True)[:14]
    for item in recent:
        record = dict(item)
        try:
            p = Path(root) / item['date'].replace('-', '/') / 'index.html'
            if p.exists():
                old = {k: v for k, v, _, _ in tags(p.read_text(encoding='utf-8'))}
                record['title'] = old.get('title', '')
                record['ogTitle'] = old.get('og:title', '')
                if old.get('description') and old['description'] != record.get('summary'):
                    # A stale mirrored description may itself have repeated an older one.
                    previous.append({'date': item['date'], 'description': old['description']})
        except (OSError, UnicodeError):
            pass
        previous.append(record)
    return previous


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('dates', nargs='*', help='Edition dates, YYYY-MM-DD')
    parser.add_argument('--root', type=Path, default=ROOT)
    parser.add_argument('--recent', type=int, default=10)
    parser.add_argument('--fix', action='store_true', help='Repair mismatched metadata locally')
    parser.add_argument('--web-footer', action='store_true', help='With --fix, replace the legacy web footer')
    parser.add_argument('--warn-only', action='store_true', help='Report mismatches without a failing exit code')
    args = parser.parse_args()
    issues = json.loads((args.root / 'data/issues.json').read_text(encoding='utf-8'))
    by_date = {i['date']: i for i in issues}
    dates = args.dates or sorted(by_date, reverse=True)[:args.recent]
    failed = 0
    for day in dates:
        issue = by_date.get(day)
        if issue is None:
            print(f'FAIL {day}: no same-date issue record')
            failed += 1
            continue
        path = args.root / day.replace('-', '/') / 'index.html'
        try:
            page = path.read_text(encoding='utf-8')
            previous = load_previous(args.root, issues, day)
            if args.fix:
                new = repair(page, issue, previous)
                if args.web_footer:
                    new = replace_web_footer(new, issue)
                if new != page:
                    path.write_text(new, encoding='utf-8')
                page = new
            errors, _ = check(page, issue, previous)
        except (OSError, ValueError) as exc:
            errors = [str(exc)]
        if errors:
            failed += 1
            print(f'FAIL {day}: ' + '; '.join(errors))
        else:
            print(f'PASS {day}')
    print(f'{len(dates) - failed}/{len(dates)} editions passed')
    return 1 if failed and not args.warn_only else 0


if __name__ == '__main__':
    raise SystemExit(main())
