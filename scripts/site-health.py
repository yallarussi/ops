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
  - one page per path family from the sitemap, and the stylesheet each one links (this is the
    check that would have caught 927 pages serving no CSS: the sample, not the tool, was blind)
    --no-families skips it
"""
import json, re, sys, urllib.parse, urllib.request, urllib.error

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


CSS_LINK = re.compile(r'<link[^>]+href=["\']([^"\']+\.css[^"\']*)["\']', re.I)


def families(locs):
    """Group sitemap urls by their first path segment: the page families of a site."""
    fams = {}
    for u in locs:
        path = urllib.parse.urlparse(u).path.strip('/')
        seg = path.split('/')[0] if path else '(root)'
        fams.setdefault(seg or '(root)', []).append(u)
    return fams


def probe_family(site, url, asset_cache):
    """One page from a family: does it answer, and does the CSS it links actually load?

    The lesson behind this: 927 pages served no CSS for a day and every check passed, because
    every check opened the home page. Sample every family, and fetch what each page points at.
    """
    problems = []
    st, _, body = get(url)
    html = body.decode('utf-8', 'replace')
    if st != 200:
        return [f'{url} answered {st}'], 0
    if len(html) < 500:
        problems.append(f'{url} is only {len(html)} bytes')
    if '</html>' not in html.lower():
        problems.append(f'{url} has no closing </html> (truncated page?)')
    css = [urllib.parse.urljoin(url, h) for h in CSS_LINK.findall(html)]
    if not css:
        problems.append(f'{url} links no stylesheet at all')
    checked = 0
    for c in dict.fromkeys(css):
        if c in asset_cache:
            cst, clen, ctype = asset_cache[c]
        else:
            cst, chdr, cbody = get(c)
            clen = len(cbody)
            ctype = chdr.get('content-type', '')
            asset_cache[c] = (cst, clen, ctype)
        checked += 1
        if cst != 200:
            problems.append(f'{url} -> {c} answered {cst}')
        elif clen < 500:
            problems.append(f'{url} -> {c} is only {clen} bytes')
        elif 'html' in ctype:
            problems.append(f'{url} -> {c} served as {ctype}, not css')
    return problems, checked


MAX_FAMILIES = 40


def pick(fams, cap=MAX_FAMILIES):
    """Evenly spread the sample when a site has more families than the cap.

    Small sites get full coverage. On a site with 258 families the sample still touches every
    part of the path space instead of the first 40 names in alphabetical order.
    """
    keys = sorted(fams)
    if len(keys) <= cap:
        return keys
    step = len(keys) / cap
    picked = [keys[int(i * step)] for i in range(cap)]
    if '(root)' in keys and '(root)' not in picked:
        picked[0] = '(root)'
    return picked


def check(site, cfg, sample_families=True):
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

    if sample_families and locs:
        fams = families(locs)
        cache = {}
        prob = []
        assets = 0
        for fam in pick(fams):
            p, n = probe_family(site, fams[fam][0], cache)
            prob += p
            assets += n
        out['families'] = len(fams)
        out['families_sampled'] = len(pick(fams))
        out['family_assets'] = assets
        if prob:
            out['problems'] += prob[:10]
            if len(prob) > 10:
                out['problems'].append(f'... and {len(prob) - 10} more family problems')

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
    sample = '--no-families' not in argv
    results = [check(s, c, sample) for s, c in SITES.items()]
    failed = [r for r in results if r['problems']]
    if as_json:
        print(json.dumps({'sites': results, 'ok': not failed}, ensure_ascii=False, indent=1))
    else:
        for r in results:
            print(f"{r['site']}: home {r.get('home')} · sitemap {r.get('sitemap_urls')} urls "
                  f"({r.get('sitemap_no_trailing_slash')} without slash) · 404 check {r.get('missing_path_status')}"
                  + (f" · key {'ok' if r.get('indexnow_key_matches') else 'FAIL'}" if 'indexnow_key_matches' in r else '')
                  + (f" · families {r.get('families_sampled')}/{r.get('families')} sampled, {r.get('family_assets')} assets"
                     if 'families' in r else '')
                  + (f" · data v{r.get('data_version')} ({r.get('data_count')}/{r.get('data_word_count')}) age={r.get('data_age')}"
                     if 'data_version' in r else ''))
            for p in r['problems']:
                print('   !', p)
        print('\n' + ('ALL OK' if not failed else f'{len(failed)} site(s) with problems'))
    return 0 if not failed else 1


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
