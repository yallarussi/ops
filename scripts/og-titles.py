#!/usr/bin/env python3
"""Pages that share one social title: the WhatsApp card shows the wrong page.

On 2026-12-25, 38 pages of yallarussi.com carried an `og:title` belonging to another page: 25 of
them showed the title of `/en/hotel-reception` and 13 showed the first lesson's title. Nothing broke
- the page rendered, the title tag was right - but every share of those pages on WhatsApp showed
somebody else's page. It was found by hand, page by page.

This finds it by walking the sitemap: it reads each page's `<title>` and its `og:title`, then reports

  * an og:title shared by more than one URL   (the bug above)
  * a page with no og:title at all
  * an og:title that does not share a single word with the page's own <title>

    python3 scripts/og-titles.py yallarussi.com --limit 200
    python3 scripts/og-titles.py yallarussi.com --full --json

Exit 0 unless --gate is given, then exit 1 when any page shares its social title with another page.
"""
import argparse
import concurrent.futures as cf
import html
import json
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET

UA = 'InstinctBot/1.0 (+https://yallarussi.com/bot) og-titles'
SITEMAP_CANDIDATES = ('/sitemap.xml', '/sitemap_index.xml')
LOC = re.compile(r'<loc>\s*([^<\s]+)\s*</loc>', re.I)
TITLE = re.compile(r'<title[^>]*>(.*?)</title>', re.I | re.S)
OG = re.compile(r'<meta[^>]+property=["\']og:title["\'][^>]+content=["\'](.*?)["\']', re.I | re.S)
OG2 = re.compile(r'<meta[^>]+content=["\'](.*?)["\'][^>]+property=["\']og:title["\']', re.I | re.S)
WORD = re.compile(r'[\w\u0600-\u06FF]{3,}', re.UNICODE)


def get(url, timeout=25):
    req = urllib.request.Request(url, headers={'User-Agent': UA})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, r.read().decode('utf-8', 'replace')
    except urllib.error.HTTPError as e:
        return e.code, ''
    except Exception:
        return 0, ''


def sitemap_urls(site):
    for cand in SITEMAP_CANDIDATES:
        st, body = get('https://' + site + cand)
        if st != 200 or not body:
            continue
        urls = LOC.findall(body)
        if any(u.endswith('.xml') for u in urls):
            out = []
            for sub in urls:
                st2, b2 = get(sub)
                if st2 == 200 and b2:
                    out.extend(LOC.findall(b2))
            if out:
                return out, 'https://' + site + cand
        if urls:
            return urls, 'https://' + site + cand
    return [], None


def one(url):
    st, body = get(url)
    if st != 200 or not body:
        return {'url': url, 'status': st}
    t = TITLE.search(body)
    o = OG.search(body) or OG2.search(body)
    return {
        'url': url,
        'status': st,
        'title': html.unescape(t.group(1).strip()) if t else '',
        'og': html.unescape(o.group(1).strip()) if o else '',
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('site')
    ap.add_argument('--limit', type=int, default=200)
    ap.add_argument('--full', action='store_true')
    ap.add_argument('--workers', type=int, default=8)
    ap.add_argument('--gate', action='store_true')
    ap.add_argument('--json', action='store_true')
    a = ap.parse_args()

    urls, src = sitemap_urls(a.site)
    if not urls:
        print('no sitemap on %s' % a.site, file=sys.stderr)
        return 2
    total = len(urls)
    if not a.full:
        urls = urls[:a.limit]

    with cf.ThreadPoolExecutor(max_workers=a.workers) as ex:
        pages = [p for p in ex.map(one, urls) if p.get('status') == 200]

    by_og = {}
    for p in pages:
        if p.get('og'):
            by_og.setdefault(p['og'], []).append(p['url'])
    shared = {k: v for k, v in by_og.items() if len(v) > 1}
    missing = [p['url'] for p in pages if not p.get('og')]
    unrelated = []
    for p in pages:
        if not p.get('og') or not p.get('title'):
            continue
        t = set(w.lower() for w in WORD.findall(p['title']))
        o = set(w.lower() for w in WORD.findall(p['og']))
        if t and o and not (t & o):
            unrelated.append({'url': p['url'], 'title': p['title'], 'og': p['og']})

    out = {
        'site': a.site,
        'sitemap': src,
        'pages_in_sitemap': total,
        'pages_checked': len(pages),
        'shared_og_title_groups': len(shared),
        'pages_affected': sum(len(v) for v in shared.values()),
        'shared_examples': [{'og': k, 'pages': v[:6], 'count': len(v)}
                            for k, v in sorted(shared.items(), key=lambda kv: -len(kv[1]))[:10]],
        'missing_og_title': missing[:20],
        'missing_count': len(missing),
        'unrelated_og_title': unrelated[:20],
        'unrelated_count': len(unrelated),
        'note': 'A shared og:title means every share of those pages shows one page\'s title. '
                'Nothing looks broken in a browser, which is why it survives.',
    }

    if a.json:
        print(json.dumps(out, ensure_ascii=False, indent=1))
    else:
        print('%s: %d of %d pages checked, %d share a social title (%d pages), %d have none'
              % (a.site, len(pages), total, len(shared), out['pages_affected'], len(missing)))
        for ex in out['shared_examples']:
            print('  x%d  "%s"' % (ex['count'], ex['og'][:90]))
            for u in ex['pages'][:3]:
                print('        %s' % u)
        for u in missing[:5]:
            print('  no og:title: %s' % u)
        for r in unrelated[:5]:
            print('  unrelated: %s\n     title: %s\n     og:    %s' % (r['url'], r['title'][:70], r['og'][:70]))
    if a.gate and shared:
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
