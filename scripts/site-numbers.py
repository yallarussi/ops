#!/usr/bin/env python3
"""One numbers tool for the three sites: visitors, top pages, and how much of it is bots.

Two ways to run it:

  1. From a Cloudflare dashboard session (no token needed):
       tools cloud_browser execute-js --script-file scripts/cf-dump.js   -> dump.json
       python3 scripts/site-numbers.py --dump dump.json

  2. With an API token that has Account Analytics:Read (for CI):
       CLOUDFLARE_API_TOKEN=... python3 scripts/site-numbers.py [YYYY-MM-DD]

Either way it writes numbers/YYYY-MM-DD.json and numbers/latest.json and prints the JSON.
No secret is ever stored in this file.
"""
import json, os, sys, datetime, urllib.request, urllib.error

ACCOUNT_ID = '8c551e84b4d76e31e0f0634dee2ad4a7'
ZONES = {
    'emtehanaty.com': 'f8736e73beb3350b3d38fef9a5a12376',
    'mintkash.com': '217c7c16d325d3f28e303a73d86a64c9',
    'yallarussi.com': '6b74eef29a2a5b037eb82ba0ceed5944',
}
API = 'https://api.cloudflare.com/client/v4/graphql'
CAIRO = datetime.timezone(datetime.timedelta(hours=2))

# Our own tooling: these requests are us, not an audience. Tools should put "InstinctBot"
# in their user agent so this stays exact.
OURS_MARKERS = (
    'instinctbot', 'site-mirror', 'yallarussiaudit', 'yallarussi-indexnow', 'yallarussi-competitor',
    'emtehanaty-api', 'hreflang gate', 'indexnow', 'audit', 'gate',
)
# Generic HTTP clients: tooling or scanners, never a person reading the site.
TOOLING_MARKERS = ('curl', 'wget', 'python-requests', 'python-urllib', 'go-http', 'httpclient',
                   'java/', 'okhttp', 'libwww', 'node-fetch', 'axios')
# Crawlers and scanners: not human. Search crawlers are wanted - never block them.
BOT_MARKERS = (
    'bot', 'crawl', 'spider', 'scan', 'leakix', 'l9scan', 'headless', 'phantom', 'scrapy',
    'compatible;', 'facebookexternalhit', 'uptimerobot', 'semrush', 'mj12', 'dotbot',
    'ahrefs', 'yandex', 'gptbot', 'amazonbot', 'bing', 'applebot', 'petal', 'bytespider',
    'zgrab', 'masscan', 'nmap', 'expanse', 'nuclei', 'censys', 'shodan', 'firebase',
    'nginx-ssl', 'early hints',
)
NOISE_PREFIX = ('/cdn-cgi', '/.well-known', '/assets/', '/_next/')
NOISE_EXT = ('.css', '.js', '.mjs', '.png', '.jpg', '.jpeg', '.webp', '.svg', '.ico',
             '.woff', '.woff2', '.ttf', '.webmanifest', '.xml', '.txt', '.map', '.json')

TOTALS_Q = """query($zone:String!,$d:Date){
  viewer{zones(filter:{zoneTag:$zone}){
    httpRequests1dGroups(limit:2,filter:{date_geq:$d,date_leq:$d}){
      dimensions{date} sum{requests pageViews bytes} uniq{uniques}
    }}}}"""
DIM_Q = """query($zone:String!,$since:Time,$until:Time){
  viewer{zones(filter:{zoneTag:$zone}){
    httpRequestsAdaptiveGroups(limit:%d,filter:{datetime_geq:$since,datetime_leq:$until},orderBy:[count_DESC]){
      count dimensions{%s}
    }}}}"""


def bucket(ua):
    """ours | tooling | bot | human"""
    low = (ua or '').lower()
    if any(m in low for m in OURS_MARKERS):
        return 'ours'
    if any(m in low for m in TOOLING_MARKERS):
        return 'tooling'
    if any(m in low for m in BOT_MARKERS):
        return 'bot'
    return 'human'


def is_noise(path):
    if not path:
        return True
    if path.startswith(NOISE_PREFIX):
        return True
    return path.lower().endswith(NOISE_EXT)


def gql(token, query, variables):
    body = json.dumps({'query': query, 'variables': variables}).encode()
    req = urllib.request.Request(API, data=body, method='POST', headers={
        'Authorization': 'Bearer ' + token, 'Content-Type': 'application/json'})
    try:
        with urllib.request.urlopen(req, timeout=45) as r:
            return json.loads(r.read())
    except urllib.error.HTTPError as e:
        return {'errors': [{'message': f'HTTP {e.code}'}]}


def api_dump(token, day):
    """Shape the API results exactly like cf-dump.js so one formatter serves both."""
    out = {'day': day, 'sites': {}}
    for name, zid in ZONES.items():
        t = gql(token, TOTALS_Q, {'zone': zid, 'd': day})
        rec = {'totals': (((t.get('data') or {}).get('viewer') or {}).get('zones') or [{}])[0].get('httpRequests1dGroups') or []}
        for key, dim, limit in (('user_agents', 'userAgent', 200), ('ips', 'clientIP', 20),
                                ('countries', 'clientCountryName', 50),
                                ('paths', 'clientRequestPath', 60)):
            d = gql(token, DIM_Q % (limit, dim), {'zone': zid, 'since': f'{day}T00:00:00Z',
                                                  'until': f'{day}T23:59:59Z'})
            zone = (((d.get('data') or {}).get('viewer') or {}).get('zones') or [{}])[0]
            rec[key] = [{'n': g['count'], 'v': list(g['dimensions'].values())[0]}
                        for g in (zone.get('httpRequestsAdaptiveGroups') or [])]
        out['sites'][name] = rec
    return out


SEARCH_REFERRERS = ('google.', 'bing.', 'yandex.', 'duckduckgo.', 'search.yahoo', 'ahrefs')
SOCIAL_REFERRERS = ('facebook.', 'instagram.', 't.co', 'twitter.', 'x.com', 'tiktok.', 'linkedin.', 'telegram', 'whatsapp')


def summarise(site):
    totals = (site.get('totals') or [{}])[0] or {}
    s = totals.get('sum') or {}
    u = totals.get('uniq') or {}
    uas = site.get('user_agents') or []
    counted = sum(x['n'] for x in uas)
    sums = {'ours': 0, 'tooling': 0, 'bot': 0, 'human': 0}
    for x in uas:
        sums[bucket(x['v'])] += x['n']
    egypt = sum(x['n'] for x in (site.get('countries') or []) if x['v'] == 'EG')
    top_pages = [{'path': x['v'], 'count': x['n']}
                 for x in (site.get('paths') or []) if not is_noise(x['v'])][:3]
    top_ours = sorted([x for x in uas if bucket(x['v']) == 'ours'], key=lambda x: -x['n'])[:5]

    # Egypt only: the same four buckets, so the audience number can never hide a bot
    eg_uas = site.get('eg_user_agents') or []
    eg_sum = {'ours': 0, 'tooling': 0, 'bot': 0, 'human': 0}
    for x in eg_uas:
        eg_sum[bucket(x['v'])] += x['n']
    eg_ips = site.get('eg_ips') or []

    # referrers: who sent people, split from search engines and social
    refs = site.get('referers') or []
    direct = sum(x['n'] for x in refs if not (x['v'] or '').strip())
    search = sum(x['n'] for x in refs if any(k in (x['v'] or '').lower() for k in SEARCH_REFERRERS))
    social = sum(x['n'] for x in refs if any(k in (x['v'] or '').lower() for k in SOCIAL_REFERRERS))
    other = [{'referer': x['v'], 'requests': x['n']} for x in refs
             if (x['v'] or '').strip()
             and not any(k in (x['v'] or '').lower() for k in SEARCH_REFERRERS + SOCIAL_REFERRERS)][:5]
    referers = ({'available': True, 'direct': direct, 'search_engines': search,
                 'social': social, 'other': other} if refs else
                {'available': False,
                 'reason': site.get('referer_error') or
                           'the referer dimension is not available on this zone plan - '
                           'use Search Console or Cloudflare Web Analytics for referrers'})
    return {
        'raw': {'uniques': u.get('uniques'), 'pageviews': s.get('pageViews'),
                'requests': s.get('requests'), 'bytes': s.get('bytes')},
        'ours': sums['ours'],
        'human': sums['human'],
        'not_human': {'tooling': sums['tooling'], 'bots_and_crawlers': sums['bot']},
        'counted_requests': counted,
        'egypt_requests': egypt,
        'egypt_breakdown': {'ours': eg_sum['ours'], 'tooling': eg_sum['tooling'],
                            'bots': eg_sum['bot'], 'human': eg_sum['human'],
                            'distinct_ips_seen': len(eg_ips)},
        'referrers': referers,
        'countries': {x['v']: x['n'] for x in (site.get('countries') or [])},
        'top_pages': top_pages,
        'top_our_agents': [{'agent': x['v'][:60], 'requests': x['n']} for x in top_ours],
    }


def main():
    args = sys.argv[1:]
    if args and args[0] == '--dump':
        dump = json.load(open(args[1], encoding='utf-8'))
        day = dump.get('day') or (datetime.datetime.now(CAIRO).date() - datetime.timedelta(days=1)).isoformat()
        source = 'Cloudflare dashboard session (read-only GraphQL)'
    else:
        token = os.environ.get('CLOUDFLARE_API_TOKEN', '').strip()
        if not token:
            print(json.dumps({'error': 'neither --dump nor CLOUDFLARE_API_TOKEN given'}))
            return 2
        day = args[0] if args else (datetime.datetime.now(CAIRO).date() - datetime.timedelta(days=1)).isoformat()
        dump = api_dump(token, day)
        source = 'Cloudflare zone analytics API'

    # countries never seen before in any earlier numbers file
    seen_countries = set()
    if os.path.isdir('numbers'):
        for fn in sorted(os.listdir('numbers')):
            if not fn.endswith('.json') or fn == 'latest.json' or fn.startswith(day):
                continue
            try:
                old = json.load(open(os.path.join('numbers', fn), encoding='utf-8'))
            except Exception:
                continue
            for site_rec in (old.get('sites') or {}).values():
                seen_countries |= set((site_rec.get('countries') or {}).keys())

    out = {'date': day,
           'generated_at': datetime.datetime.now(CAIRO).isoformat(timespec='seconds'),
           'units': {
               'raw.requests': 'HTTP requests (any file: html, css, js, json, pdf)',
               'raw.uniques': "Cloudflare's unique visitors for the day (approximate, includes bots)",
               'ours': 'requests whose user agent is one of our own tools',
               'human': 'requests that are not ours, not an HTTP client, not a known bot - an estimate, not a person count',
               'egypt_requests': 'HTTP requests from Egypt',
               'egypt_breakdown.human': 'Egypt requests that look like a person; still a request count, not people',
               'referrers': 'requests by the referring site',
           },
           'source': source,
           'caveat': 'raw counts include our own tools and crawlers. human = requests that are not ours, '
                     'not an HTTP client, and not a known bot. egypt_requests is the audience signal. '
                     'Search crawlers (Ahrefs, GPTBot, Bing, Yandex) count as not-human but must not be blocked.',
           'sites': {name: summarise(site) for name, site in dump['sites'].items()}}
    for rec in out['sites'].values():
        rec['new_countries'] = sorted(set((rec.get('countries') or {}).keys()) - seen_countries) if seen_countries else []
    os.makedirs('numbers', exist_ok=True)
    blob = json.dumps(out, ensure_ascii=False, indent=1)
    open(os.path.join('numbers', f'{day}.json'), 'w', encoding='utf-8').write(blob + '\n')
    open(os.path.join('numbers', 'latest.json'), 'w', encoding='utf-8').write(blob + '\n')
    print(blob)
    return 0


if __name__ == '__main__':
    sys.exit(main())
