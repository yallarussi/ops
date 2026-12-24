#!/usr/bin/env python3
"""How many pages on a site actually carry the Web Analytics beacon?

preflight.py checks a handful of pages per site. That is enough to notice a site-wide
regression and not enough to notice a family: on 2026-12-23 preflight was green on the
families it sampled while 2255 of 2415 /w/ pages carried no beacon at all, so their visits
were never counted and nobody could see it.

This walks the sitemap instead and answers one question with a number:
  of the pages we looked at, how many carry the beacon, how many do not, and which.

    python3 scripts/beacon-audit.py emtehanaty.com                  # whole sitemap
    python3 scripts/beacon-audit.py emtehanaty.com --limit 200      # first 200 pages
    python3 scripts/beacon-audit.py emtehanaty.com --urls list.txt  # an explicit list
    python3 scripts/beacon-audit.py emtehanaty.com --full --json

Exit 0 always unless --gate is given, because a sample that finds 3 broken pages should
report them, not fail somebody's deploy. With --gate it exits 1 when any page lacks the
beacon.

Two beacon forms count as present, because the sites use both:
  * the static tag: <script ... src="https://static.cloudflareinsights.com/beacon.min.js">
  * the JS loader: code that builds that URL at runtime (a string containing
    'cloudflareinsights.com' anywhere in the document).
A page that only mentions the host in a comment is a false pass; that is accepted here
because the alternative is running the page's JavaScript, which this tool does not do.
"""
import argparse
import concurrent.futures as cf
import json
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET

UA = 'InstinctBot/1.0 (+https://yallarussi.com/bot) beacon-audit'
BEACON_HOST = 'cloudflareinsights.com'
SITEMAP_CANDIDATES = ('/sitemap.xml', '/sitemap_index.xml', '/sitemap-index.xml')
LOC = re.compile(r'<loc>\s*([^<\s]+)\s*</loc>', re.I)


def get(url, timeout=25):
    req = urllib.request.Request(url, headers={'User-Agent': UA})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, r.read()
    except urllib.error.HTTPError as e:
        return e.code, b''
    except Exception:
        return 0, b''


def sitemap_urls(site):
    """Every <loc> in the site's sitemap, following one level of sitemap index."""
    base = 'https://' + site
    for cand in SITEMAP_CANDIDATES:
        st, body = get(base + cand)
        if st != 200 or not body:
            continue
        text = body.decode('utf-8', 'replace')
        urls = LOC.findall(text)
        if not urls:
            continue
        if any(u.endswith('.xml') or 'sitemap' in u for u in urls):
            out = []
            for sub in urls:
                st2, body2 = get(sub)
                if st2 == 200 and body2:
                    out.extend(LOC.findall(body2.decode('utf-8', 'replace')))
            if out:
                return out, base + cand
        return urls, base + cand
    return [], None


def check(url):
    st, body = get(url)
    if st != 200:
        return {'url': url, 'status': st, 'beacon': None, 'bytes': len(body)}
    html = body.decode('utf-8', 'replace')
    return {'url': url, 'status': st, 'beacon': BEACON_HOST in html, 'bytes': len(body)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('site')
    ap.add_argument('--limit', type=int, default=0, help='check only the first N pages (0 = all)')
    ap.add_argument('--urls', help='file with one URL per line, instead of the sitemap')
    ap.add_argument('--workers', type=int, default=8)
    ap.add_argument('--gate', action='store_true', help='exit 1 if any page lacks the beacon')
    ap.add_argument('--json', action='store_true')
    args = ap.parse_args()

    if args.urls:
        urls = [u.strip() for u in open(args.urls, encoding='utf-8') if u.strip()]
        source = args.urls
    else:
        urls, source = sitemap_urls(args.site)
    if not urls:
        print('no urls: no sitemap found on %s' % args.site, file=sys.stderr)
        return 2
    total_found = len(urls)
    if args.limit:
        urls = urls[:args.limit]

    results = []
    with cf.ThreadPoolExecutor(max_workers=args.workers) as ex:
        for r in ex.map(check, urls):
            results.append(r)

    ok = [r for r in results if r['beacon'] is True]
    missing = [r for r in results if r['beacon'] is False]
    errored = [r for r in results if r['beacon'] is None]
    checked = len(ok) + len(missing)

    out = {
        'site': args.site,
        'sitemap': source,
        'pages_in_sitemap': total_found,
        'pages_checked': len(results),
        'beacon_present': len(ok),
        'beacon_missing': len(missing),
        'fetch_failed': len(errored),
        'missing_sample': [r['url'] for r in missing[:25]],
        'fetch_failed_sample': [r['url'] + ' (%s)' % r['status'] for r in errored[:10]],
        'note': 'A page that carries no beacon has its visits uncounted. This checks the served '
                'HTML, not whether the beacon fires.',
    }
    if checked:
        out['missing_pct'] = round(100.0 * len(missing) / checked, 1)

    if args.json:
        print(json.dumps(out, ensure_ascii=False, indent=1))
    else:
        print('%s: %d of %d pages checked carry the beacon, %d do not, %d could not be fetched'
              % (args.site, len(ok), checked, len(missing), len(errored)))
        if out.get('missing_pct') is not None:
            print('  missing: %s%% of checked pages' % out['missing_pct'])
        print('  source: %s (%d urls in sitemap, checked %d)' % (source, total_found, len(results)))
        for u in out['missing_sample']:
            print('   ! no beacon: %s' % u)
        if len(missing) > len(out['missing_sample']):
            print('   ... and %d more' % (len(missing) - len(out['missing_sample'])))
        for u in out['fetch_failed_sample']:
            print('   ? fetch failed: %s' % u)

    if args.gate and missing:
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
