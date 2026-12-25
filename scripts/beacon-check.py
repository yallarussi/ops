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
import re
import sys
import urllib.request

# The value the beacon must carry is the site's **site_token**, not its site_tag. They are two
# different 32-hex strings and the dashboard shows the tag far more prominently, which is how the
# tag ended up in the snippets. On 2026-12-25 the account API returned both for every site:
#   emtehanaty  tag 683b8ec3cae1435eb88e68a5fa929f69  token 4e5d6c39f459497b80632b430cef2449
#   yallarussi  tag aba3574b4bc94c82934bc36409c963b1  token 1f87ada4d92d4800aeaab8cc83a2dbcc
#   mintkash    tag cc17feb7e5a2454683400b998316a971  token 93c859c2aba34ed998734e6318da3495
# Every site was sending the tag, so from the day the edge injection stopped (2026-12-23, when the
# sites moved from automatic injection to the JS snippet) the beacon kept sending and Cloudflare
# kept dropping it: emtehanaty and yallarussi recorded no rows at all on 23 and 24 December.
SITES = {
    'yallarussi.com': {
        'token': '1f87ada4d92d4800aeaab8cc83a2dbcc',
        'pages': ['/', '/library', '/7-days'],
    },
    'emtehanaty.com': {
        'token': '4e5d6c39f459497b80632b430cef2449',
        'pages': ['/'],
    },
    'mintkash.com': {
        'token': '93c859c2aba34ed998734e6318da3495',
        'pages': ['/', '/app/'],
    },
    # the app host carries the same site as mintkash.com
    'app.mintkash.com': {
        'token': '93c859c2aba34ed998734e6318da3495',
        'pages': ['/', '/signup'],
    },
}
# Warn-only sites: a gap that should stay visible without blocking an unrelated deploy.
WARN = {}

# Pages that must NOT carry a beacon, with the reason, so a red run always means a real gap.
# Rule from the mintkash repo (scripts/analytics-exempt.txt, commit afeff60, 2026-12-23):
# "no analytics beacon on any page that takes credentials, personal data or payment/withdrawal."
# For these pages the test inverts: a beacon is the failure, its absence is the pass.
EXPECTED_ABSENT = {
    ('app.mintkash.com', '/signup'):
        'takes credentials; beacon removed on purpose 2026-12-23 '
        '(yallarussi/mintkash scripts/analytics-exempt.txt, commit afeff60)',
}
UA = 'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36'


def fetch(url):
    req = urllib.request.Request(url, headers={'User-Agent': UA})
    with urllib.request.urlopen(req, timeout=25) as r:
        return r.status, r.read().decode('utf-8', 'replace')


def beacon_token(html):
    """The Web Analytics token the page will load, or None when the beacon is missing.

    Two shapes are in use on these sites, and both are fine:
      1. a plain tag:  <script defer src=".../beacon.min.js" data-cf-beacon='{"token": "..."}'>
      2. a loader:     s.src = '.../beacon.min.js'; s.setAttribute('data-cf-beacon', '{"token": "..."}')
    So the test is: the beacon script is referenced AND a 32-hex token is present with it.
    """
    if 'static.cloudflareinsights.com/beacon.min.js' not in html:
        return None
    m = re.search(r'"token"\s*:\s*"([0-9a-fA-F]{32})"', html)
    if m:
        return m.group(1).lower()
    m = re.search(r'token\s*[:=]\s*["\']([0-9a-fA-F]{32})["\']', html)
    return m.group(1).lower() if m else None


def check(site, conf):
    rows = []
    for page in conf['pages']:
        url = 'https://' + site + page
        row = {'url': url, 'ok': False}
        absent_reason = EXPECTED_ABSENT.get((site, page))
        try:
            status, html = fetch(url)
            row['http'] = status
            token = beacon_token(html)
            row['token'] = token
            if absent_reason:
                row['expected'] = 'absent'
                row['reason'] = absent_reason
                if status != 200:
                    row['why'] = 'HTTP %s' % status
                elif token is not None:
                    row['why'] = ('beacon present on a page that must not carry one: '
                                  'this page takes credentials (%s)' % absent_reason)
                else:
                    row['ok'] = True
                rows.append(row)
                continue
            if status != 200:
                row['why'] = 'HTTP %s' % status
            elif token is None:
                row['why'] = 'no data-cf-beacon tag in the served HTML'
            elif token != conf['token']:
                row['why'] = ('wrong token: the page sends %s, the site token is %s. '
                              'Cloudflare accepts only the site token; a page sending anything '
                              'else loads the beacon and the data is dropped.'
                              % (token, conf['token']))
            else:
                row['ok'] = True
        except Exception as e:
            row['why'] = '%s: %s' % (type(e).__name__, e)
        rows.append(row)
    return rows


def main():
    as_json = '--json' in sys.argv[1:]
    out = {'sites': {}, 'warn': {}, 'failed': []}
    for site, conf in SITES.items():
        rows = check(site, conf)
        out['sites'][site] = rows
        for r in rows:
            if not r['ok']:
                out['failed'].append(r)
    for site, conf in WARN.items():
        out['warn'][site] = check(site, conf)
    if as_json:
        print(json.dumps(out, indent=1))
    else:
        for site, rows in out['sites'].items():
            for r in rows:
                print(('PASS ' if r['ok'] else 'FAIL ') + r['url'] +
                      ('' if r['ok'] else '  <- ' + r.get('why', '')))
        for site, rows in out['warn'].items():
            for r in rows:
                print(('WARN-OK ' if r['ok'] else 'WARN ') + r['url'] +
                      ('' if r['ok'] else '  <- ' + r.get('why', '')))
        print('\n%d page(s) failed, %d warning(s)' % (len(out['failed']),
              sum(1 for rows in out['warn'].values() for r in rows if not r['ok'])))
    return 1 if out['failed'] else 0


if __name__ == '__main__':
    sys.exit(main())
