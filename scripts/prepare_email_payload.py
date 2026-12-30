#!/usr/bin/env python3
"""Compile complete public edition content into email payloads; sends no email."""
from __future__ import annotations
import hashlib
import html
import json
import re
from datetime import date, datetime
from pathlib import Path
from urllib.parse import urljoin, urlsplit
from zoneinfo import ZoneInfo
from bs4 import BeautifulSoup, NavigableString

ROOT = Path(__file__).resolve().parents[1]
SITE = 'https://woodsrun.forestenterprise.org'
from book_rotation import featured_item, resource_heading
from daily_resources import START as RESOURCE_START, validate_feature
from market_table import table_cells, table_html, DETAIL_STYLE, validate_market_table
from brandx_sponsor import validate_sponsor, sponsor_plain
from tracked_ad_links import DIRECT, WET_WOODS_KEYS, ad_url
UNSUB = '{{{RESEND_UNSUBSCRIBE_URL}}}'
BODY_STYLE='font-family:Arial,Helvetica,sans-serif;font-size:16px;line-height:25px;color:#333333;'
SUPPORT_STYLE='display:block;box-sizing:border-box;width:100%;padding:16px 20px;border:2px solid #b49757;border-radius:6px;background-color:#244631;color:#ffffff;font-family:Arial,Helvetica,sans-serif;font-size:18px;font-weight:700;line-height:26px;text-align:center;text-decoration:none;'
LINK_STYLE='font-family:Arial,Helvetica,sans-serif;font-size:16px;line-height:25px;color:#1f5b3a;'


SOCIAL_FOLLOW_START = '2026-11-11'
NEWSLETTER_CARD_START = '2026-12-23'
LEGACY_NEWSLETTER_FOOTER_TEXT = 'Click here to setup a weekly custom email newsletter for your organization.'
APPROVED_NEWSLETTER_CARD_HTML_TEMPLATE = (
    '<table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" '
    'class="newsletter-service-card" style="width:100%;margin:24px 0 20px;border-collapse:separate;">'
    '<tr><td bgcolor="#1f3b2b" align="center" style="background-color:#1f3b2b;border:1px solid #1f3b2b;'
    'border-top:4px solid #b49757;border-radius:8px;padding:22px 16px 24px;">'
    '<p style="margin:0 0 8px;font-family:Arial,Helvetica,sans-serif;font-size:12px;line-height:16px;'
    'font-weight:bold;letter-spacing:1px;color:#e3c98a;text-align:center;">CUSTOM NEWSLETTERS FOR ORGANIZATIONS</p>'
    '<h2 style="margin:0 0 10px;font-family:Georgia,Times New Roman,serif;font-size:21px;line-height:27px;'
    'font-weight:bold;color:#ffffff;text-align:center;">Want a weekly newsletter for your organization?</h2>'
    '<p style="margin:0 0 18px;font-family:Arial,Helvetica,sans-serif;font-size:15px;line-height:22px;'
    'color:#f2eee5;text-align:center;">The Forest Business School researches, writes, and sends a weekly briefing in your organization&#39;s voice.</p>'
    '<table role="presentation" cellpadding="0" cellspacing="0" border="0" align="center" style="margin:0 auto;border-collapse:separate;">'
    '<tr><td bgcolor="#b49757" align="center" style="background-color:#b49757;border-radius:6px;">'
    '<a href="{url}" style="display:inline-block;padding:13px 8px;font-family:Arial,Helvetica,sans-serif;'
    'font-size:13px;line-height:20px;font-weight:bold;color:#1f3b2b;text-align:center;text-decoration:none;'
    'white-space:nowrap;border-radius:6px;">Explore the newsletter service &rarr;</a>'
    '</td></tr></table></td></tr></table>'
)


def approved_newsletter_card_html(day):
    return APPROVED_NEWSLETTER_CARD_HTML_TEMPLATE.format(url=html.escape(ad_url('newsletter-footer', day, 'email'), quote=True))


def approved_newsletter_card_text(day):
    return (
        'Want a weekly newsletter for your organization?\n'
        "The Forest Business School researches, writes, and sends a weekly briefing in your organization's voice.\n"
        'Explore the newsletter service: ' + ad_url('newsletter-footer', day, 'email')
    )


def validate_approved_newsletter_card(html_doc, text_doc, day, require_unsubscribe=True):
    if day < NEWSLETTER_CARD_START:
        return []
    errors = []
    expected_html = approved_newsletter_card_html(day)
    expected_text = approved_newsletter_card_text(day)
    tracked_url = ad_url('newsletter-footer', day, 'email')
    if html_doc.count('class="newsletter-service-card"') != 1:
        errors.append('HTML must contain exactly one newsletter-service-card')
    if expected_html not in html_doc:
        errors.append('HTML card does not match exact approved green-and-gold template')
    if html_doc.count(tracked_url) != 1:
        errors.append('HTML must contain exactly one date-specific tracked newsletter-footer CTA')
    if text_doc.count(tracked_url) != 1:
        errors.append('Plain text must contain exactly one date-specific tracked newsletter-footer URL')
    if expected_text not in text_doc:
        errors.append('Plain text missing exact approved newsletter-service card block')
    if re.search(r'class\s*=\s*["\'][^"\']*\bnewsletter-service-footer\b', html_doc, re.I) or LEGACY_NEWSLETTER_FOOTER_TEXT in html_doc:
        errors.append('Legacy plain underlined newsletter-service footer remains in HTML')
    if LEGACY_NEWSLETTER_FOOTER_TEXT in text_doc:
        errors.append('Legacy plain newsletter-service footer remains in plain text')
    social_idx = html_doc.find('class="social-follow"')
    card_idx = html_doc.find('class="newsletter-service-card"')
    if social_idx != -1 and card_idx != -1 and not (social_idx < card_idx):
        errors.append('HTML card must appear below the four-profile social row')
    if require_unsubscribe:
        if html_doc.count(UNSUB) != 1:
            errors.append('HTML must contain exactly one unsubscribe placeholder')
        if text_doc.count(UNSUB) != 1:
            errors.append('Plain text must contain exactly one unsubscribe placeholder')
        unsub_html_idx = html_doc.find(UNSUB)
        unsub_text_idx = text_doc.find(UNSUB)
        if card_idx != -1 and unsub_html_idx != -1 and not (card_idx < unsub_html_idx):
            errors.append('HTML card must appear before unsubscribe')
        text_card_idx = text_doc.find(expected_text)
        if text_card_idx != -1 and unsub_text_idx != -1 and not (text_card_idx < unsub_text_idx):
            errors.append('Plain-text card must appear before unsubscribe')
    return errors


def enforce_approved_newsletter_card(html_doc, text_doc, day, require_unsubscribe=True):
    if day < NEWSLETTER_CARD_START:
        return html_doc, text_doc
    if not validate_approved_newsletter_card(html_doc, text_doc, day, require_unsubscribe=require_unsubscribe):
        return html_doc, text_doc
    card_html = approved_newsletter_card_html(day)
    card_text = approved_newsletter_card_text(day)
    h = re.sub(r'<table\b[^>]*class\s*=\s*["\'][^"\']*\bnewsletter-service-card\b[^"\']*["\'][^>]*>[\s\S]*?</table\s*></td></tr></table\s*>', '', html_doc, flags=re.I)
    h = re.sub(r'<table\b[^>]*class\s*=\s*["\'][^"\']*\bnewsletter-service-card\b[^"\']*["\'][^>]*>[\s\S]*?</table\s*>', '', h, flags=re.I)
    legacy_re = re.compile(r'<p\b[^>]*class\s*=\s*["\'][^"\']*\bnewsletter-service-footer\b[^"\']*["\'][^>]*>[\s\S]*?</p\s*>', re.I)
    if legacy_re.search(h):
        replaced = {'done': False}
        def _rep(_m):
            if replaced['done']:
                return ''
            replaced['done'] = True
            return card_html
        h = legacy_re.sub(_rep, h)
    elif re.search(r'<p\b[^>]*>[\s\S]*?\{\{\{RESEND_UNSUBSCRIBE_URL\}\}\}[\s\S]*?</p\s*>', h, re.I):
        h = re.sub(r'(<p\b[^>]*>[\s\S]*?\{\{\{RESEND_UNSUBSCRIBE_URL\}\}\}[\s\S]*?</p\s*>)', lambda m: card_html + m.group(1), h, count=1, flags=re.I)
    else:
        h = h.replace('</td></tr></table></td></tr></table></body></html>', card_html + '</td></tr></table></td></tr></table></body></html>', 1)

    t = re.sub(r'(?:\n\n)?Want a weekly newsletter for your organization\?[\s\S]*?Explore the newsletter service:[^\n]*', '', text_doc)
    legacy_txt_re = re.compile(r'(?:\n\n)?' + re.escape(LEGACY_NEWSLETTER_FOOTER_TEXT) + r'(?:[\s\n]+https?://[^\s\n]+)?')
    if legacy_txt_re.search(t):
        replaced_t = {'done': False}
        def _rep_t(_m):
            if replaced_t['done']:
                return ''
            replaced_t['done'] = True
            return '\n\n' + card_text
        t = legacy_txt_re.sub(_rep_t, t)
    elif '\n\nUnsubscribe: ' + UNSUB in t:
        t = t.replace('\n\nUnsubscribe: ' + UNSUB, '\n\n' + card_text + '\n\nUnsubscribe: ' + UNSUB, 1)
    else:
        t = t.rstrip() + '\n\n' + card_text
    t = re.sub(r'\n{3,}', '\n\n', t).strip()

    errs = validate_approved_newsletter_card(h, t, day, require_unsubscribe=require_unsubscribe)
    if errs:
        raise ValueError('Approved newsletter-service card validation failed after rebuild: ' + '; '.join(errs))
    return h, t
SOCIAL_FOLLOW_LINKS = (
    ('X', 'https://x.com/ForestBizSchool'),
    ('Instagram', 'https://www.instagram.com/northeastforests/'),
    ('LinkedIn', 'https://www.linkedin.com/in/steve-bick-loggingchance/'),
    ('YouTube', 'https://www.youtube.com/channel/UCq-PscVBAKjmVE39qb2NyCg'),
)


def validate_social_follow(soup):
    """Validate supplied navigation, then consume it once in the email footer."""
    panels = soup.select('.social-follow')
    if len(panels) > 1:
        raise ValueError('Duplicate social-follow navigation')
    for panel in panels:
        links = []
        for anchor in panel.find_all('a', recursive=False):
            label = anchor.get_text(' ', strip=True)
            if not label:
                image = anchor.find('img')
                label = ' '.join((image.get('alt') if image else '').split())
            links.append((label, anchor.get('href')))
        if (panel.name != 'nav' or len(links) != len(SOCIAL_FOLLOW_LINKS)
                or set(links) != set(SOCIAL_FOLLOW_LINKS)):
            raise ValueError('Social-follow navigation must contain the four approved profiles')
        panel.decompose()


def social_follow_html():
    """Two fixed-width columns with readable text, no icon or CSS dependency."""
    style = ('display:block;padding:12px 4px;border:1px solid #1f5b3a;'
             'border-radius:4px;background-color:#1f3b2b;color:#ffffff;'
             'font-family:Arial,Helvetica,sans-serif;font-size:16px;'
             'font-weight:bold;line-height:22px;text-align:center;text-decoration:none;')
    rows = []
    for offset in (0, 2):
        cells = ''.join(
            f'<td width="50%" style="width:50%;padding:4px;">'
            f'<a href="{url}" aria-label="Follow on {name}" style="{style}">{name}</a></td>'
            for name, url in SOCIAL_FOLLOW_LINKS[offset:offset + 2])
        rows.append('<tr>' + cells + '</tr>')
    return (f'<p style="{BODY_STYLE}">Follow along</p>'
            '<table class="social-follow" width="100%" cellpadding="0" cellspacing="0" '
            'border="0" role="presentation" style="width:100%;table-layout:fixed;">'
            + ''.join(rows) + '</table>')


def normalize_url(value: str) -> str:
    value=urljoin(SITE+'/', value.strip())
    if value == 'tel:+12698577804':
        return value
    parsed=urlsplit(value)
    if parsed.scheme not in ('https','http','mailto'):
        raise ValueError('Unsafe link in public issue')
    if parsed.hostname in ('woodsrun.forestenterprise.org','woods-run-digest.steve760060.chatgpt.site'):
        value=SITE+parsed.path+('?' + parsed.query if parsed.query else '')+('#'+parsed.fragment if parsed.fragment else '')
    if parsed.hostname == 'unsubscribe.resend.com' or 'token=' in parsed.query:
        raise ValueError('Personalized token must not enter a public email artifact')
    return value


def inline(node, urls: set[str]) -> str:
    if isinstance(node,NavigableString):return html.escape(str(node))
    if node.name in ('script','style','iframe','form','input','button','video'):
        raise ValueError('Active content is not allowed in the email source')
    children=''.join(inline(child,urls) for child in node.children)
    if node.name=='a':
        address=normalize_url(node.get('href',''))
        urls.add(address)
        style = SUPPORT_STYLE if "support-cta" in node.get("class", []) else LINK_STYLE
        return f'<a href="{html.escape(address,quote=True)}" style="{style}">{children}</a>'
    if node.name=='img':
        address=normalize_url(node.get('src',''))
        urls.add(address)
        alt=' '.join(node.get('alt','').split())
        return f'<img src="{html.escape(address,quote=True)}" alt="{html.escape(alt,quote=True)}" style="display:block;max-width:100%;height:auto;">'
    if node.name=='span' and node.find_parent('table', id='market-table'):
        return '<span style="'+DETAIL_STYLE+'">'+children+'</span>'
    if node.name=='br':return '<br>'
    if node.name in ('em','i'):return '<em>'+children+'</em>'
    return children



def canonical_market_table(table, urls):
    """Preserve the checked Site table's typography and weekday spotlight."""
    rows = table_cells(table)
    for row in rows:
        for cell in row:
            inline(cell, urls)  # Retain URL validation and active-content rejection.
    safe = BeautifulSoup(str(table), 'html.parser').table
    allowed_tags = {'table','colgroup','col','thead','tbody','tr','th','td','span','br','a','strong','b','em','i'}
    allowed_attrs = {'id','aria-label','border','cellpadding','cellspacing','width','style','scope','align','bgcolor','data-featured-indicator','href'}
    for node in [safe] + safe.find_all(True):
        if node.name not in allowed_tags:
            raise ValueError('Unsupported element in canonical market table')
        if re.search(r'url\s*\(|expression\s*\(|@|\\', node.get('style', ''), re.I):
            raise ValueError('Unsafe style in canonical market table')
        node.attrs = {key:value for key,value in node.attrs.items() if key in allowed_attrs}
        if node.name == 'a':
            node['href'] = normalize_url(node.get('href', ''))
    return str(safe)


def newsletter_service_panel(article, day):
    """Recognize the canonical service ad without treating its layout as market data."""
    panels = article.select('section.newsletter-service-ad')
    if not panels:
        return None
    panel = panels[0]
    heading = panel.select_one('h2')
    link = panel.select('a[href]')
    expected_link = ad_url('newsletter-service', day, 'web')
    sharing = panel.find_next_sibling()
    top = panel.find_all(recursive=False)
    if (len(panels) != 1 or day < '2026-11-17'
            or date.fromisoformat(day).weekday() not in (1, 4)
            or panel.attrs != {'class': ['newsletter-service-ad'], 'data-service': 'newsletter',
                               'data-service-date': day}
            or not heading or heading.get_text(' ', strip=True) != 'Your news. Your audience. No extra work.'
            or len(link) != 1 or link[0]['href'] not in (expected_link, DIRECT['newsletter-service'])
            or not sharing or 'growth-strip' not in sharing.get('class', [])
            or len(top) != 1 or top[0].name != 'table' or top[0].get('id') != 'newsletter-service-panel'):
        raise ValueError('Invalid canonical newsletter-service panel')
    # Preserve its authored markup, but permit only the inert elements and
    # attributes of the approved presentation table.
    allowed = {
        'table': {'cellpadding', 'cellspacing', 'id', 'role', 'style', 'width'},
        'tr': set(), 'td': {'bgcolor', 'style'}, 'p': {'style'},
        'h2': {'style'}, 'a': {'href', 'style'},
    }
    for node in panel.find_all():
        if (node.name not in allowed or node.attrs.keys() - allowed[node.name]
                or re.search(r'url\s*\(|expression\s*\(|@|\\', node.get('style', ''), re.I)):
            raise ValueError('Unsupported markup in canonical newsletter-service panel')
    link[0]['href'] = ad_url('newsletter-service', day, 'email')
    return panel


def wet_woods_christmas_panel(article, day):
    panels = article.select('section.wet-woods-christmas')
    if not panels:
        return None
    dates = {f'2026-12-{n:02}' for n in (6,8,10,13,15,17,20,22,24)}
    if len(panels) != 1 or day not in dates:
        raise ValueError('Unexpected Wet Woods Christmas placement')
    panel = panels[0]
    images = panel.find_all('img')
    anchors = panel.find_all('a')
    if (panel.get('data-ad-date') != day or len(images) != 1 or
            images[0].get('src') != SITE + '/assets/wet-woods-christmas/' + day + '.jpg' or
            not images[0].get('alt') or
            len(anchors) != len(WET_WOODS_KEYS) or
            any(a.get('href') not in (ad_url(key, day, 'web'), DIRECT[key]) for key, a in zip(WET_WOODS_KEYS, anchors)) or
            not panel.select_one('table#wet-woods-christmas-ad')):
        raise ValueError('Invalid Wet Woods Christmas painting or book links')
    allowed = {
        'table': {'id','data-ad','width','cellpadding','cellspacing','border','role','style'},
        'tr': set(), 'td': {'style'}, 'img': {'src','width','height','border','alt','style'},
        'p': {'style'}, 'h2': {'style'}, 'i': set(), 'a': {'href','style'},
    }
    for node in panel.find_all(True):
        if (node.name not in allowed or node.attrs.keys() - allowed[node.name] or
                re.search(r'url\s*\(|expression\s*\(|@|\\', node.get('style',''), re.I)):
            raise ValueError('Unsupported Wet Woods Christmas markup')
    for key, anchor in zip(WET_WOODS_KEYS, anchors):
        anchor['href'] = ad_url(key, day, 'email')
    return panel


ALPHA_DAYS = {'2026-12-15', '2026-12-18'} | {
    date.fromordinal(date(2026, 12, 22).toordinal() + n).isoformat()
    for n in range(90)
    if date.fromordinal(date(2026, 12, 22).toordinal() + n).weekday() in (1, 4)
}
ALPHA_TRACKER = 'https://woods-run-counter.steve760060.chatgpt.site/go/alpha?placement='
ALPHA_IMAGE = SITE + '/assets/sponsors/alpha-nurseries-foliage.jpg'
ALPHA_CONTACT = ['mailto:sales@alphanurseries.com', 'tel:+12698577804']


def alpha_panel(article, day):
    panels = article.select('section.alpha-nurseries-ad')
    if not panels:
        # Tracking is noncritical: an absent ad must never stop the digest.
        return None
    if len(panels) != 1 or day not in ALPHA_DAYS:
        raise ValueError('Unexpected Alpha Nurseries placement')
    panel = panels[0]
    web_link = ALPHA_TRACKER + day + '-web'
    email_link = ALPHA_TRACKER + day + '-email'
    links = panel.select('a')
    if (panel.get('data-ad-date') != day or
            [a.get('href') for a in links] != [web_link, web_link] + ALPHA_CONTACT or
            [img.get('src') for img in panel.select('img')] != [ALPHA_IMAGE] or
            panel.select_one('a a')):
        raise ValueError('Invalid Alpha Nurseries ad links or asset')
    allowed = {'table': {'width','cellpadding','cellspacing','border','role','style'},
               'tr': set(), 'td': {'style'}, 'a': {'href','style'},
               'img': {'src','width','alt','style'}, 'span': {'style'}, 'br': set(), 'strong': set()}
    for node in panel.find_all(True):
        if (node.name not in allowed or node.attrs.keys() - allowed[node.name] or
                re.search(r'url\s*\(|expression\s*\(|@|\\', node.get('style',''), re.I)):
            raise ValueError('Unsupported Alpha Nurseries ad markup')
    for a in links[:2]:
        a['href'] = email_link
    return panel


def grok_referral_panel(article, day):
    """Retain the approved boxed offer and route its exact CTA through dated email tracking."""
    if day < '2026-12-22':
        return None
    direct = 'https://grok.com/refer/bot?code=TJGBNJMNYJR7'
    tracker = 'https://woods-run-counter.steve760060.chatgpt.site/go/wrd-ad/grok-offer?placement='
    web, email_url = tracker + day + '-web', tracker + day + '-email'
    # Existing allowed offer only; never add or schedule an offer here.
    for a in article.select('a[href]'):
        if a.get('href') in (direct, web):
            a['href'] = email_url
    panels = article.select('section.grok-referral-note')
    if len(panels) != 1:
        return None
    panel = panels[0]
    if [a.get('href') for a in panel.select('a[href]')] != [email_url, 'https://spacexsi.com/legal/referral-program-terms']:
        return None
    permitted = {'section': {'class','data-edition-date','style','aria-label'}, 'h2': {'style'}, 'p': {'style'}, 'a': {'href','style'}, 'strong': set(), 'em': set()}
    for part in [panel]+panel.find_all(True):
        if (part.name not in permitted or part.attrs.keys()-permitted[part.name] or
                re.search(r'url\s*\(|expression\s*\(|@|\\',part.get('style',''),re.I)):
            return None
    return panel


def compile_payload(page: str, issue: dict) -> dict:
    soup=BeautifulSoup(page,'html.parser')
    article=soup.select_one('article.edition-wrap')
    if article is None:raise ValueError('Complete edition article not found')
    if issue['displayDate'] not in article.get_text(' ',strip=True):raise ValueError('Edition date mismatch')
    if issue['date'] >= SOCIAL_FOLLOW_START:
        validate_social_follow(soup)
    service_footers = soup.select('p.newsletter-service-footer')
    if len(service_footers) > 1:
        raise ValueError('Duplicate newsletter-service footer')
    service_footer = service_footers[0] if service_footers else None
    service_text = 'Click here to setup a weekly custom email newsletter for your organization.'
    service_url = ad_url('newsletter-footer', issue['date'], 'email')
    footer_web = ad_url('newsletter-footer', issue['date'], 'web')
    if service_footer:
        anchors = service_footer.find_all('a')
        if (len(anchors) != 1 or anchors[0].get('href') not in (footer_web, DIRECT['newsletter-footer'])
                or service_footer.get_text(' ', strip=True) != service_text):
            raise ValueError('Invalid newsletter-service footer')
        service_footer.decompose()
    sponsor = validate_sponsor(article, issue['date'])
    service_panel = newsletter_service_panel(article, issue['date'])
    wet_ad = wet_woods_christmas_panel(article, issue['date'])
    alpha_ad = alpha_panel(article, issue['date'])
    grok_panel = grok_referral_panel(article, issue['date'])
    forest_art = article.select('section.forest-art')
    if len(forest_art) > 1 or (forest_art and date.fromisoformat(issue['date']).weekday() != 0):
        raise ValueError('Forest Art must be a single Monday feature')
    forest_art = forest_art[0] if forest_art else None
    if forest_art:
        for part in [forest_art] + forest_art.find_all(True):
            if part.name not in {'section', 'h2', 'p', 'a', 'strong', 'em'}:
                raise ValueError('Unsupported Forest Art markup')
            if re.search(r'url\s*\(|expression\s*\(|@|\\', part.get('style', ''), re.I):
                raise ValueError('Unsafe Forest Art style')
            part.attrs = {k: v for k, v in part.attrs.items() if k in {'class', 'style', 'href'}}
            if part.name == 'a':
                part['href'] = normalize_url(part.get('href', ''))
    publisher_notes = article.select('section.publisher-note')
    if len(publisher_notes) > 1:
        raise ValueError('Duplicate publisher note')
    publisher_note = publisher_notes[0] if publisher_notes else None
    if publisher_note:
        allowed = {'section': {'class','aria-labelledby','style'}, 'h2': {'id','style'},
                   'p': {'style'}, 'a': {'href','style'}}
        for part in [publisher_note] + publisher_note.find_all(True):
            if (part.name not in allowed or part.attrs.keys() - allowed[part.name] or
                    re.search(r'url\\s*\\(|expression\\s*\\(|@|\\\\', part.get('style', ''), re.I)):
                raise ValueError('Unsupported publisher-note markup')
        # The owner approved exactly this public reader form for the milestone
        # archive and the Saturday recovery box. Keep all other links restricted.
        approved_survey = "https://docs.google.com/forms/d/e/1FAIpQLSeji-WYH7mLkCOJkwmxX5Njz3j_lj0IAKVLXr3BLmWRD1Gugw/viewform?usp=header"
        approved_id = {'2026-12-11': 'publisher-note-heading',
                       '2026-12-12': 'reader-survey-heading'}.get(issue['date'])
        for link in publisher_note.find_all('a', href=True):
            if link['href'].startswith(SITE + '/'):
                continue
            if (approved_id and publisher_note.get('aria-labelledby') == approved_id
                    and link['href'] == approved_survey):
                continue
            raise ValueError('Publisher note must link to the canonical Site or the approved reader survey')
    # Approved cards retain the sharing section immediately after the card.
    for element in article.select('nav, .edition-nav' if sponsor or service_panel else 'nav, .edition-nav, .growth-strip'):
        element.decompose()
    validate_market_table(article, issue['date'])
    approved_survey = 'https://docs.google.com/forms/d/e/1FAIpQLSeji-WYH7mLkCOJkwmxX5Njz3j_lj0IAKVLXr3BLmWRD1Gugw/viewform?usp=header'
    survey_callout = article.select_one('section.reader-survey-reminder') if '2026-12-16' <= issue['date'] <= '2026-12-18' else None
    if survey_callout:
        if len(article.select('section.reader-survey-reminder')) != 1:
            raise ValueError('Duplicate outlined survey callout')
        if survey_callout.get_text(' ', strip=True) != 'Help shape what we cover next. Take our brief reader survey.':
            raise ValueError('Altered survey callout copy')
        if [a.get('href') for a in survey_callout.select('a')] != [approved_survey]:
            raise ValueError('Altered survey callout destination')
        for part in [survey_callout] + survey_callout.find_all(True):
            if part.name not in {'section', 'p', 'a'}:
                raise ValueError('Unsupported survey callout markup')
    urls=set(); body=[]; plain=[]; source_paragraphs=[]
    for node in article.find_all(['section','div','h1','h2','h3','p','li','blockquote','figure','table']):
        if node is survey_callout:
            body.append(str(survey_callout))
            plain.extend([survey_callout.get_text(' ', strip=True), approved_survey])
            source_paragraphs.append(survey_callout.get_text(' ', strip=True))
            urls.add(approved_survey)
            continue
        if survey_callout and survey_callout in node.parents:
            continue
        if node is forest_art:
            body.append(str(forest_art))
            lines = [part.get_text(' ', strip=True) for part in forest_art.select('h2,p')]
            links = [normalize_url(a['href']) for a in forest_art.find_all('a', href=True)]
            plain.extend(['FOREST ART'] + lines[1:] + links)
            source_paragraphs.extend(['FOREST ART'] + lines[1:])
            urls.update(links)
            continue
        if forest_art and forest_art in node.parents:
            continue
        if node is publisher_note:
            body.append(str(publisher_note))
            lines = [part.get_text(' ', strip=True) for part in publisher_note.select('h2,p')]
            links = [normalize_url(a['href']) for a in publisher_note.find_all('a', href=True)]
            plain.extend(lines + links)
            source_paragraphs.extend(lines)
            urls.update(links)
            continue
        if publisher_note and publisher_note in node.parents:
            continue
        if node is sponsor:
            body.append(str(sponsor))
            texts = sponsor_plain(sponsor)
            plain.extend(texts); source_paragraphs.extend(texts)
            urls.update(a['href'] for a in sponsor.find_all('a', href=True))
            urls.update(i['src'] for i in sponsor.find_all('img', src=True))
            continue
        if node is alpha_ad:
            body.append(str(alpha_ad))
            lines = [row.get_text(' ', strip=True) for row in alpha_ad.select('tr')]
            plain.extend(lines + ['Explore Alpha Nurseries: ' + ALPHA_TRACKER + issue['date'] + '-email'])
            source_paragraphs.extend(lines)
            urls.update(normalize_url(a['href']) for a in alpha_ad.select('a'))
            urls.add(ALPHA_IMAGE)
            continue
        if alpha_ad and alpha_ad in node.parents:
            continue
        if node is grok_panel:
            inner = ''.join(str(part) for part in grok_panel.contents)
            body.append('<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="margin:20px 0 26px;border:2px solid #244735;background:#f2f6ee;"><tr><td style="padding:20px 22px;">'+inner+'</td></tr></table>')
            lines = [part.get_text(' ', strip=True) for part in grok_panel.select('h2,p')]
            links = [normalize_url(a['href']) for a in grok_panel.find_all('a',href=True)]
            plain.extend(lines + links); source_paragraphs.extend(lines); urls.update(links)
            continue
        if grok_panel and grok_panel in node.parents:
            continue
        if node is wet_ad:
            body.append(str(wet_ad))
            lines = [part.get_text(' ', strip=True) for part in wet_ad.select('p,h2,a[href]')]
            links = [normalize_url(a['href']) for a in wet_ad.find_all('a', href=True)]
            plain.extend(lines + links)
            source_paragraphs.extend(lines)
            urls.update(links)
            urls.update(i['src'] for i in wet_ad.find_all('img', src=True))
            continue
        if node is service_panel:
            body.append(str(service_panel))
            lines = [part.get_text(' ', strip=True) for part in service_panel.select('p,h2,a[href]')]
            links = [normalize_url(a['href']) for a in service_panel.find_all('a', href=True)]
            plain.extend(lines + links)
            source_paragraphs.extend(lines)
            urls.update(links)
            continue
        if node.name == 'section' or node.find_parent('section', class_=('brandx-sponsor', 'newsletter-service-ad', 'wet-woods-christmas')):
            continue
        if node.name == 'div' and not ((sponsor or service_panel) and 'growth-actions' in node.get('class', [])):
            continue
        if any(p.name in ('p','li','blockquote','figure') for p in node.parents if p is not article):continue
        if node.find_parent('table'):continue
        if node.name == 'table':
            rows = table_cells(node)
            body.append(canonical_market_table(node, urls))
            plain.append('Indicator | Latest | Change')
            for row in rows:
                texts = [' '.join(cell.get_text(' ', strip=True).split()) for cell in row]
                source_paragraphs.extend(texts)
                plain.append(' | '.join(texts))
                for cell in row:
                    for anchor in cell.find_all('a', href=True):
                        plain.append(normalize_url(anchor['href']))
            continue
        text=' '.join(node.get_text(' ',strip=True).split())
        rendered=inline(node,urls)
        if node.name=='figure':
            if not node.find('img',src=True):continue
            body.append(f'<div style="margin-top:20px;margin-bottom:20px;">{rendered}</div>')
            alt=' '.join((node.find('img').get('alt') or '').split())
            if alt:plain.append('Image: '+alt)
            continue
        if not text:continue
        source_paragraphs.append(text)
        if node.name.startswith('h'):
            level=node.name
            style='font-family:Georgia,Times New Roman,serif;font-size:24px;line-height:30px;color:#1f3b2b;'
        else:level='p';style=BODY_STYLE
        body.append(f'<{level} style="{style}">{rendered}</{level}>')
        plain.append(text)
        for anchor in node.find_all('a',href=True):plain.append(normalize_url(anchor['href']))
    if len(source_paragraphs)<5:raise ValueError('Edition content is too short')
    all_expected={normalize_url(a['href']) for a in article.find_all('a',href=True)}
    expected={link for link in all_expected if link not in ALPHA_CONTACT}
    if all_expected-urls:raise ValueError('Source link lost while compiling email')
    item = (validate_feature(article, issue) if issue['date'] >= RESOURCE_START
            else featured_item(issue['date']))
    title, link = (item['title'], item['url']) if item else (None, None)
    if issue['date'] < RESOURCE_START and link not in urls:
        label=('Open '+html.escape(title)) if item.get('kind')=='app' else ('Explore '+html.escape(title))
        heading = resource_heading(issue['date'])
        title_html = (f'Books &amp; Apps: {html.escape(title)}</h2>' if heading == 'BOOKS & APPS'
                      else f'{html.escape(heading)}</h2><h3>{html.escape(title)}</h3>')
        body.append(f'<h2 style="font-family:Georgia,Times New Roman,serif;font-size:22px;line-height:28px;color:#1f3b2b;">{title_html}<p style="{BODY_STYLE}">{html.escape(item["description"])}</p><p style="{BODY_STYLE}"><a href="{link}" style="{LINK_STYLE}">{label}</a></p>')
        plain.extend((['BOOKS & APPS: '+title] if heading == 'BOOKS & APPS' else [heading,title])+[item['description'],link]);urls.add(link)
    page_url=SITE+issue['url'];subscribe=SITE+'/subscribe/'
    body.append(f'<p style="{BODY_STYLE}"><a href="{page_url}" style="{LINK_STYLE}">Read today’s web edition</a> · <a href="{subscribe}" style="{LINK_STYLE}">Subscribe</a></p>')
    plain.extend(['Read today’s web edition: '+page_url,'Subscribe: '+subscribe]);urls.update([page_url,subscribe])
    if issue['date'] >= SOCIAL_FOLLOW_START:
        body.append(social_follow_html())
        plain.extend(['Follow along'] + [f'{name}: {url}' for name, url in SOCIAL_FOLLOW_LINKS])
        urls.update(url for _, url in SOCIAL_FOLLOW_LINKS)
    if issue['date'] >= NEWSLETTER_CARD_START:
        body.append(approved_newsletter_card_html(issue['date']))
        plain.append(approved_newsletter_card_text(issue['date']))
        urls.add(service_url)
    elif service_footer is not None:
        body.append(f'<p class="newsletter-service-footer" style="margin:20px 0 0;font-family:Arial,Helvetica,sans-serif;font-size:13px;line-height:20px;"><a href="{service_url}" style="font-size:13px;color:#365644;text-decoration:underline;">{service_text}</a></p>')
        plain.append(service_text + ' ' + service_url)
        urls.add(service_url)
    marker='<!-- OWNER_TEST_BANNER -->'
    wrapper='<!DOCTYPE html><html><head><meta charset="UTF-8"><meta name="viewport" content="width=device-width, initial-scale=1.0"><meta http-equiv="X-UA-Compatible" content="IE=edge"></head><body style="margin-top:0;margin-right:0;margin-bottom:0;margin-left:0;background-color:#f2eee5;"><table width="100%" cellpadding="0" cellspacing="0" border="0" role="presentation"><tr><td bgcolor="#f2eee5" align="center" style="background-color:#f2eee5;padding-top:24px;padding-bottom:24px;"><table width="600" cellpadding="0" cellspacing="0" border="0" role="presentation" style="max-width:600px;width:100%;"><tr><td bgcolor="#fffdf8" style="background-color:#fffdf8;padding-top:28px;padding-right:30px;padding-bottom:28px;padding-left:30px;">'+marker+'<h1 style="font-family:Georgia,Times New Roman,serif;font-size:28px;line-height:34px;color:#1f3b2b;">'+('<span style="display:block;font-size:13px;line-height:16px;font-weight:normal;">The</span> ' if issue['date'] >= '2026-11-30' else '')+'WOODS RUN DIGEST</h1>'
    footer='</td></tr></table></td></tr></table></body></html>'
    full='\n'.join(body);text='\n\n'.join(plain)
    for paragraph in source_paragraphs:
        if paragraph not in text:raise ValueError('A source paragraph was lost')
    sub_html, sub_text = enforce_approved_newsletter_card(
        wrapper + full + f'<p style="{BODY_STYLE}"><a href="{UNSUB}" style="{LINK_STYLE}">Unsubscribe</a></p>' + footer,
        text + '\n\nUnsubscribe: ' + UNSUB,
        issue['date'],
        require_unsubscribe=True,
    )
    owner_html, owner_text = enforce_approved_newsletter_card(
        wrapper + full + footer,
        text,
        issue['date'],
        require_unsubscribe=False,
    )
    return {'date':issue['date'],'subject':issue.get('emailSubject') or issue.get('subject') or ('Woods Run Digest — '+issue['displayDate']),
            'html':sub_html,
            'text':sub_text,
            'owner_test_html':owner_html,'owner_test_text':owner_text,
            'source_urls':sorted(expected),'all_urls':sorted(urls),'source_paragraph_count':len(source_paragraphs),
            'featured_item':dict(item) if item else None, 'featured_book':{'title':title,'url':link} if item else None,'links_preserved':True}


def main():
    today=datetime.now(ZoneInfo('America/Denver')).date().isoformat()
    issue=next((i for i in json.loads((ROOT/'data/issues.json').read_text()) if i.get('date')==today),None)
    if not issue:raise ValueError('Current-date edition is missing')
    page=(ROOT/today.replace('-','/')/'index.html').read_bytes()
    payload=compile_payload(page.decode('utf-8'),issue)
    payload['source_sha256']=hashlib.sha256(json.dumps(issue,sort_keys=True,ensure_ascii=False).encode()+b'\n'+page).hexdigest()
    output=ROOT/'data/email-payloads'/f'{today}.json';output.parent.mkdir(parents=True,exist_ok=True)
    output.write_text(json.dumps(payload,ensure_ascii=False,indent=2)+'\n')
    print(json.dumps({'email_payload_ready':str(output.relative_to(ROOT)),'date':today,'links_preserved':True,'source_paragraph_count':payload['source_paragraph_count'],'featured_item':payload['featured_item'],'featured_book':payload['featured_book'],'email_sent':False}))

if __name__=='__main__':main()



