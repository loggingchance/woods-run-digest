"""Links for the approved WRD paid/house ad placements (not editorial URLs)."""

TRACKING_START = '2026-12-20'
TRACKER = 'https://woods-run-counter.steve760060.chatgpt.site/go/wrd-ad/'
DIRECT = {
    'wet-woods-amazon': 'https://a.co/d/0g0a51td',
    'wet-woods': 'https://wetwoods.xyz/',
    'newsletter-footer': 'https://news.forestenterprise.org/',
    'newsletter-service': 'mailto:steve@northeastforests.com?subject=Weekly%20newsletter%20service',
}
WET_WOODS_KEYS = ('wet-woods-amazon', 'wet-woods')


def ad_url(key, day, channel):
    if channel not in ('web', 'email'):
        raise ValueError('Unknown Woods Run ad channel')
    if day < TRACKING_START:
        return DIRECT[key]
    return f'{TRACKER}{key}?placement={day}-{channel}'
