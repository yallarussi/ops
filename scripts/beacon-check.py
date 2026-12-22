#!/usr/bin/env python3
"""Fail the build when a site stops sending Web Analytics (RUM) pageviews.

Why: the only visitor number we have that is not a request count is Cloudflare Web Analytics.
A site rebuild can silently drop the beacon script tag - the same way a rebuild drops ad slots
and sitemap entries - and then every visit to that site disappears from the numbers while the
site still looks fine. On 2026-12-22 yallarussi.com served no beacon on /, /library or /7-days
at all, so its visitor count had been measuring nothing.

Checks, per site, on a few real pages:
  - the page answers 200
  - it contains a <script ... data-cf-beacon='{"token": "..."}'> tag
  - the token equals the site's registered Web Analytics tag

Exit code 0 only when every page passes. No secrets, no writes, stdlib only.

Usage: python3 scripts/beacon-check.py [--json]
"""
import json
import sys
import urllib.request

SITES = {
    'yallarussi.com': {
        'token': 'aba3574b4bc94c82934bc36409c963b1',
        'pages': ['/', '/library', '/7-days'],
    },
    'emtehanaty.com': {
        'token': '683b8ec3cae1435eb88e68a5fa929f69',
        'pages': ['/'],
    },
    'mintkash.com': {
        'token': 'cc17feb7e5a2454683400b998316a971',
        'pages': ['/', '/app/'],
    },
}
UA = 'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36'


def fetch(url):
    req = urllib.request.Request(url, headers={'User-Agent': UA})
    with urllib.request.urlopen(req, timeout=25) as r:
        return r.status, r.read().decode('utf-8', 'replace')


def beacon_token(html):
    """The token inside data-cf-beacon, or None when the tag is missing."""
    i = html.find('data-cf-beacon')
    if i < 0:
        return None
    # the attribute value may be single or double quoted
    j = i + len('data-cf-beacon')
    while j < len(html) and html[j] in ' =':
        j += 1
    if j >= len(html) or html[j] not in '\'"':
        return None
    q = html[j]
    k = html.find(q, j + 1)
    raw = html[j + 1:k]
    try:
        return json.loads(raw).get('token')
    except Exception:
        return None


def check(site, conf):
    rows = []
    for page in conf['pages']:
        url = 'https://' + site + page
        row = {'url': url, 'ok': False}
        try:
            status, html = fetch(url)
            row['http'] = status
            token = beacon_token(html)
            row['token'] = token
            if status != 200:
                row['why'] = 'HTTP %s' % status
            elif token is None:
                row['why'] = 'no data-cf-beacon tag in the served HTML'
            elif token != conf['token']:
                row['why'] = 'wrong token: expected %s' % conf['token']
            else:
                row['ok'] = True
        except Exception as e:
            row['why'] = '%s: %s' % (type(e).__name__, e)
        rows.append(row)
    return rows


def main():
    as_json = '--json' in sys.argv[1:]
    out = {'sites': {}, 'failed': []}
    for site, conf in SITES.items():
        rows = check(site, conf)
        out['sites'][site] = rows
        for r in rows:
            if not r['ok']:
                out['failed'].append(r)
    if as_json:
        print(json.dumps(out, indent=1))
    else:
        for site, rows in out['sites'].items():
            for r in rows:
                print(('PASS ' if r['ok'] else 'FAIL ') + r['url'] +
                      ('' if r['ok'] else '  <- ' + r.get('why', '')))
        print('\n%d page(s) failed' % len(out['failed']))
    return 1 if out['failed'] else 0


if __name__ == '__main__':
    sys.exit(main())
