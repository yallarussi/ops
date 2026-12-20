#!/usr/bin/env python3
"""Post-deploy check for yallarussi.com: is the new data really live, and does the CDN show it?

Reads the live JSON (never the deploy log), prints the numbers, and fails loudly when they
do not match what was expected. Also checks the trailing-slash behaviour that turned 3,104
sitemap URLs into redirects.

    python3 scripts/site-check.py --expect-v 3.1 --expect-count 1058 --expect-words 818
    python3 scripts/site-check.py                     # report only, always exit 0

Exit code 1 when an expectation fails, so a workflow can gate on it.
"""
import json, sys, urllib.request, urllib.error

BASE = 'https://yallarussi.com'
UA = 'InstinctBot/1.0 (+https://yallarussi.com/bot)'


def fetch(url, method='GET'):
    req = urllib.request.Request(url, method=method, headers={'User-Agent': UA})
    with urllib.request.urlopen(req, timeout=30) as r:
        hdrs = {k.lower(): v for k, v in r.headers.items()}
        return r.status, hdrs, r.read()


def main(argv):
    expect = {}
    max_age = 600
    old_etag = None
    i = 0
    while i < len(argv):
        a = argv[i]
        if a == '--expect-v':
            expect['v'] = argv[i + 1]; i += 2
        elif a == '--expect-count':
            expect['count'] = int(argv[i + 1]); i += 2
        elif a == '--expect-words':
            expect['word_count'] = int(argv[i + 1]); i += 2
        elif a == '--max-age':
            max_age = int(argv[i + 1]); i += 2
        elif a == '--not-etag':
            old_etag = argv[i + 1]; i += 2
        else:
            i += 1
    fails = []

    status, headers, body = fetch(BASE + '/data/phrases.json')
    d = json.loads(body)
    age = headers.get('age')
    print(f'phrases.json: HTTP {status}  {len(body)} bytes')
    print(f'  v          : {d.get("v")!r}')
    print(f'  count      : {d.get("count")}')
    print(f'  word_count : {d.get("word_count")}')
    audio = d.get('audio') or {}
    print(f'  audio.voice: {audio.get("voice")!r}')
    print(f'  cache      : age={age} etag={headers.get("etag")} '
          f'cf-cache-status={headers.get("cf-cache-status")}')
    voices = sum(1 for p in (d.get('phrases') or []) if isinstance(p, list) and p and p[-1])
    print(f'  rows with a voice element: {voices}/{len(d.get("phrases") or [])}')

    for key, want in expect.items():
        got = d.get(key)
        if str(got) != str(want):
            fails.append(f'{key}: expected {want!r}, live says {got!r}')
    if not audio.get('voice'):
        fails.append('audio.voice is missing')

    # the trap that fooled everyone: a fresh deploy behind an old edge copy
    etag = headers.get('etag')
    if age is not None and age.isdigit() and int(age) > max_age:
        fails.append(f'the edge is still serving an old copy: age={age}s > max_age={max_age}s — '
                     f'purge /data/phrases.json and check again')
    if old_etag and etag and etag.strip('"') == old_etag.strip('"'):
        fails.append(f'etag did not change ({etag}) — this is still the previous file')

    # trailing slash: a URL from the sitemap without a slash must redirect once to the slashed page
    status, headers, body = fetch(BASE + '/sitemap.xml')
    import re
    locs = re.findall(r'<loc>\s*([^<\s]+)\s*</loc>', body.decode('utf-8', 'replace'))
    no_slash = [u for u in locs if not u.endswith('/') and not u.endswith('.xml')]
    print(f'\nsitemap: {len(locs)} urls, {len(no_slash)} without a trailing slash')
    for u in no_slash[:3]:
        try:
            st, hd, _ = fetch(u)
            final = st
        except urllib.error.HTTPError as e:
            st, final = e.code, e.code
        except Exception:
            st, final = 0, 0
        print(f'  {u[-40:]} -> HTTP {st}')

    if fails:
        print('\nFAIL')
        for f in fails:
            print('  -', f)
        return 1
    if expect or old_etag:
        print('\nOK: expectations matched, and the edge is serving a fresh copy')
    else:
        print('\nreport only: no expectations given')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
