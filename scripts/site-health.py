#!/usr/bin/env python3
"""One health check for the three live sites: is it up, is the sitemap right, are the key files there?

No secrets, no login, read-only. Any office can run it before or after a deploy.

    python3 scripts/site-health.py            # human output, exit 1 if anything fails
    python3 scripts/site-health.py --json     # machine output for other tools

Checks per site:
  - homepage answers 200
  - sitemap.xml answers 200 and how many URLs it lists (and how many lack a trailing slash)
  - a URL that should not exist returns 404 (not a soft 200)
  - the IndexNow key file, when the site has one, returns 200 with exactly the key
  - yallarussi.com: /data/phrases.json answers 200 and reports its version and row counts
"""
import json, re, sys, urllib.request, urllib.error

UA = 'InstinctBot/1.0 (+https://yallarussi.com/bot)'
SITES = {
    'yallarussi.com': {'indexnow_key': '763d04a5fbb99798a08eb917bef3fe37', 'data': '/data/phrases.json'},
    'emtehanaty.com': {'indexnow_key': '1a33375eb08a67602ff2c67b44c06401', 'data': None},
    'mintkash.com': {'indexnow_key': None, 'data': None},
}
MISSING_PATH = '/this-page-should-not-exist-instinct-check/'


def get(url, method='GET'):
    req = urllib.request.Request(url, method=method, headers={'User-Agent': UA})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return r.status, {k.lower(): v for k, v in r.headers.items()}, r.read()
    except urllib.error.HTTPError as e:
        return e.code, {}, b''
    except Exception as e:
        return 0, {}, str(e).encode()


def check(site, cfg):
    out = {'site': site, 'problems': []}
    st, hdrs, body = get(f'https://{site}/')
    out['home'] = st
    if st != 200:
        out['problems'].append(f'homepage answered {st}')

    st, hdrs, body = get(f'https://{site}/sitemap.xml')
    locs = re.findall(r'<loc>\s*([^<\s]+)\s*</loc>', body.decode('utf-8', 'replace')) if st == 200 else []
    out['sitemap_status'] = st
    out['sitemap_urls'] = len(locs)
    out['sitemap_no_trailing_slash'] = sum(1 for u in locs if not u.endswith('/') and not u.endswith('.xml'))
    if st != 200 or not locs:
        out['problems'].append(f'sitemap answered {st} with {len(locs)} urls')

    st, _, _ = get(f'https://{site}{MISSING_PATH}')
    out['missing_path_status'] = st
    if st == 200:
        out['problems'].append('a URL that does not exist returns 200 (soft 404)')

    key = cfg.get('indexnow_key')
    if key:
        st, _, body = get(f'https://{site}/{key}.txt')
        text = body.decode('utf-8', 'replace').strip()
        out['indexnow_key_status'] = st
        out['indexnow_key_matches'] = (st == 200 and text == key)
        if not out['indexnow_key_matches']:
            out['problems'].append(f'IndexNow key file answered {st} and did not match the key')

    if cfg.get('data'):
        st, hdrs, body = get(f'https://{site}{cfg["data"]}')
        out['data_status'] = st
        if st == 200:
            try:
                d = json.loads(body)
                out['data_version'] = d.get('v')
                out['data_count'] = d.get('count')
                out['data_word_count'] = d.get('word_count')
                out['data_age'] = hdrs.get('age')
                out['data_etag'] = hdrs.get('etag')
            except Exception:
                out['problems'].append('data file did not parse as JSON')
        else:
            out['problems'].append(f'data file answered {st}')
    return out


def main(argv):
    as_json = '--json' in argv
    results = [check(s, c) for s, c in SITES.items()]
    failed = [r for r in results if r['problems']]
    if as_json:
        print(json.dumps({'sites': results, 'ok': not failed}, ensure_ascii=False, indent=1))
    else:
        for r in results:
            print(f"{r['site']}: home {r.get('home')} · sitemap {r.get('sitemap_urls')} urls "
                  f"({r.get('sitemap_no_trailing_slash')} without slash) · 404 check {r.get('missing_path_status')}"
                  + (f" · key {'ok' if r.get('indexnow_key_matches') else 'FAIL'}" if 'indexnow_key_matches' in r else '')
                  + (f" · data v{r.get('data_version')} ({r.get('data_count')}/{r.get('data_word_count')}) age={r.get('data_age')}"
                     if 'data_version' in r else ''))
            for p in r['problems']:
                print('   !', p)
        print('\n' + ('ALL OK' if not failed else f'{len(failed)} site(s) with problems'))
    return 0 if not failed else 1


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
