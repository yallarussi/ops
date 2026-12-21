#!/usr/bin/env python3
"""One command that answers: is this site actually serving what we think it is?

Run it before a deploy, after a deploy, and on a schedule. HTTP only, no browser, no login.

    python3 scripts/preflight.py                     # all three sites
    python3 scripts/preflight.py yallarussi.com      # one site
    python3 scripts/preflight.py --json

Exit 1 when any check fails, so a deploy lane can gate on it.

Every check here exists because that thing broke once already:
  * the ad unit script missing from a page (a rebuild dropped it)
  * two ad units on one page (atOptions is a global, two break both)
  * the ad slot hidden by CSS with nothing to show it (yallarussi, 2026-12-21: 0x0, zero income)
  * ads.txt answering 404 (a network cannot verify us)
  * the Web Analytics beacon missing, so visits silently stop counting
  * a page family serving no stylesheet (927 pages, 2026-12-20)
"""
import json, re, sys, urllib.error, urllib.parse, urllib.request

UA = 'InstinctBot/1.0 (+https://yallarussi.com/bot) preflight'
SITES = {
    'yallarussi.com': {'key': 'cdc55be282990331532c8097cbfca736', 'size': (300, 250)},
    'emtehanaty.com': {'key': '48ccd67ad2223a1a03cfc9fc9bf06224', 'size': (300, 250)},
    'mintkash.com': {'key': '00b0e1202d45dc9b8a2254b54bf39123', 'size': (320, 50)},
}
BEACON = 'cloudflareinsights.com'
CSS_LINK = re.compile(r'<link[^>]+href=["\']([^"\']+\.css[^"\']*)["\']', re.I)
HIDDEN_SLOT = re.compile(r'\.ad-slot\s*\{\s*display:\s*none', re.I)
SHOWN_SLOT = re.compile(r'\.ad-slot[^{]*:has\(', re.I)


def get(url):
    req = urllib.request.Request(url, headers={'User-Agent': UA})
    try:
        with urllib.request.urlopen(req, timeout=25) as r:
            return r.status, {k.lower(): v for k, v in r.headers.items()}, r.read()
    except urllib.error.HTTPError as e:
        return e.code, {}, b''
    except Exception:
        return 0, {}, b''


def check_site(site, cfg):
    out = {'site': site, 'problems': []}
    base = f'https://{site}'

    st, _, _ = get(f'{base}/ads.txt')
    out['ads_txt'] = st
    if st != 200:
        out['problems'].append(f'ads.txt answered {st}')

    st, _, body = get(f'{base}/')
    home = body.decode('utf-8', 'replace')
    out['home'] = st
    if st != 200:
        out['problems'].append(f'homepage answered {st}')
        return out

    units = len(re.findall(r'bauval\.org/22/', home))
    out['ad_units_on_home'] = units
    if units == 0:
        out['problems'].append('home page carries no ad unit')
    elif units > 1:
        out['problems'].append(f'home page carries {units} ad units (atOptions is a global, two break both)')
    if cfg['key'] not in home:
        out['problems'].append(f'home page does not carry the expected unit {cfg["key"][:8]}...')
    w, h = cfg['size']
    if f"'width' : {w}" not in home or f"'height' : {h}" not in home:
        out['problems'].append(f'unit size is not {w}x{h} in the snippet')

    out['beacon_on_home'] = BEACON in home
    if not out['beacon_on_home']:
        out['problems'].append('home page has no Web Analytics beacon - visits stop counting')

    css_urls = [urllib.parse.urljoin(base + '/', h) for h in CSS_LINK.findall(home)]
    out['stylesheets'] = len(css_urls)
    if not css_urls:
        out['problems'].append('home page links no stylesheet')
    hidden = shown = False
    for c in dict.fromkeys(css_urls[:4]):
        cst, _, cbody = get(c)
        if cst != 200:
            out['problems'].append(f'{c} answered {cst}')
            continue
        text = cbody.decode('utf-8', 'replace')
        hidden = hidden or bool(HIDDEN_SLOT.search(text))
        shown = shown or bool(SHOWN_SLOT.search(text))
    out['slot_hidden_by_css'] = hidden
    out['slot_has_visibility_rule'] = shown
    if hidden and not shown:
        out['problems'].append('.ad-slot is display:none with no :has() rule to show it - the ad never renders')

    st, _, sm = get(f'{base}/sitemap.xml')
    locs = re.findall(r'<loc>\s*([^<\s]+)\s*</loc>', sm.decode('utf-8', 'replace')) if st == 200 else []
    fams = {}
    for u in locs:
        seg = urllib.parse.urlparse(u).path.strip('/').split('/')
        fams.setdefault(seg[0] if seg and seg[0] else '(root)', []).append(u)
    out['families'] = len(fams)
    bad = []
    for fam in sorted(fams)[:15]:
        u = fams[fam][0]
        pst, _, pb = get(u)
        if pst != 200:
            bad.append(f'{u} answered {pst}')
            continue
        page = pb.decode('utf-8', 'replace')
        if BEACON not in page:
            bad.append(f'{u} has no beacon')
        for c in [urllib.parse.urljoin(u, x) for x in CSS_LINK.findall(page)][:1]:
            cst, _, _ = get(c)
            if cst != 200:
                bad.append(f'{u} -> {c} answered {cst}')
    out['family_problems'] = bad[:5]
    out['problems'] += bad[:5]
    return out


def main(argv):
    as_json = '--json' in argv
    sites = [a for a in argv if not a.startswith('-')] or list(SITES)
    results = [check_site(s, SITES[s]) for s in sites if s in SITES]
    failed = [r for r in results if r['problems']]
    if as_json:
        print(json.dumps({'sites': results, 'ok': not failed}, ensure_ascii=False, indent=1))
    else:
        for r in results:
            print(f"{r['site']}: home {r.get('home')} · ads.txt {r.get('ads_txt')} · "
                  f"units {r.get('ad_units_on_home')} · beacon {r.get('beacon_on_home')} · "
                  f"families {r.get('families')}")
            for p in r['problems']:
                print('   !', p)
        print('\n' + ('ALL OK' if not failed else f'{len(failed)} site(s) with problems'))
    return 0 if not failed else 1


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
