"""Subscriber compiler uses only fixed WRD ad links and retags them for email."""
import sys
import unittest
from pathlib import Path
from bs4 import BeautifulSoup
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from prepare_email_payload import newsletter_service_panel, wet_woods_christmas_panel
from tracked_ad_links import DIRECT, WET_WOODS_KEYS, ad_url

def newsletter(day):
    url = ad_url('newsletter-service',day,'web')
    return (f'<section class="newsletter-service-ad" data-service="newsletter" data-service-date="{day}">'
            '<table id="newsletter-service-panel"><tr><td><h2>Your news. Your audience. No extra work.</h2>'
            f'<a href="{url}">Talk with Steve</a></td></tr></table></section>'
            '<section class="growth-strip"><h2>Useful enough to pass along?</h2></section>')

def wet(day):
    src = f'https://woodsrun.forestenterprise.org/assets/wet-woods-christmas/{day}.jpg'
    return (f'<section class="wet-woods-christmas" data-ad-date="{day}"><table id="wet-woods-christmas-ad">'
            f'<tr><td><img src="{src}" alt="Winter"></td></tr><tr><td>'
            + ''.join(f'<a href="{ad_url(key,day,"web")}">Book</a>' for key in WET_WOODS_KEYS)
            + '</td></tr></table></section>')

class TrackedAdEmailTest(unittest.TestCase):
    def test_published_web_links_become_subscriber_email_links(self):
        day = '2026-12-22'
        soup = BeautifulSoup('<article>'+wet(day)+newsletter(day)+'<p><a href="https://news.forestenterprise.org/">footer</a></p></article>', 'html.parser')
        panel = wet_woods_christmas_panel(soup.article,day)
        self.assertEqual([a['href'] for a in panel.select('a')], [ad_url(k,day,'email') for k in WET_WOODS_KEYS])
        self.assertEqual(newsletter_service_panel(soup.article,day).a['href'], ad_url('newsletter-service',day,'email'))
        self.assertEqual(soup.article.p.a['href'], 'https://news.forestenterprise.org/')

    def test_unapproved_destination_and_wrong_placement_rejected(self):
        day = '2026-12-22'
        for source,f,key in [(wet(day),wet_woods_christmas_panel,'wet-woods-amazon'),
                             (newsletter(day),newsletter_service_panel,'newsletter-service')]:
            for substitute in ['https://example.org/',ad_url(key,day,'email'),ad_url(key,'2026-12-20','web')]:
                article = BeautifulSoup('<article>'+source.replace(ad_url(key,day,'web'),substitute)+'</article>', 'html.parser').article
                with self.assertRaises(ValueError):
                    f(article,day)

    def test_historical_versions_remain_direct(self):
        day = '2026-12-15'
        soup = BeautifulSoup('<article>'+wet(day)+newsletter(day)+'</article>', 'html.parser')
        self.assertEqual([a['href'] for a in wet_woods_christmas_panel(soup.article,day).select('a')], [DIRECT[k] for k in WET_WOODS_KEYS])
        self.assertEqual(newsletter_service_panel(soup.article,day).a['href'],DIRECT['newsletter-service'])
