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
import json, os, re, sys, datetime, urllib.request, urllib.error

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
    # deploy-lane verification: found on 2026-12-20 as the two biggest "human" IPs on yallarussi
    'deploy-verify', 'site-check', 'mozilla/5.0 verify',
    # our own checkers, found on 2026-12-22 classified as "human" and inflating human_strict:
    # yallarussi-sitemap-check (4944 requests), live-tree-check (2022), Mozilla/5.0 (verify) (1657),
    # MintKashOps (2636), MintKashSmoke (1155), MintKashVerify (395), site-auditor, preflight.
    'sitemap-check', 'live-tree-check', 'verify', 'canonical audit', 'site-auditor',
    'mintkashops', 'mintkashsmoke', 'mintkashverify', 'apidomains', 'preflight', 'site-health',
    'ad-slot', 'returning-ips', 'ip-pages',
    # the exact user agent of our own cloud browser (Chrome 158 on Linux). Our browser egressed
    # from 86.226.135.5 and presented this string on all three sites.
    'x11; linux x86_64) applewebkit/537.36 (khtml, like gecko) chrome/158.0.0.0 safari/537.36',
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
# Machine traffic: one IP or one user agent doing the work of a crowd. A real reader does not
# send 200 requests a day, and a real audience does not arrive on one user agent string.
# Cloud, hosting and proxy ranges: traffic from these is not a reader, whatever the user agent says.
# Ported from scripts/human-ips.js. Not exhaustive by design - the behavioural pass there is the
# deeper test - but it keeps the big fleets (AWS, GCP, OVH, Hetzner, DigitalOcean, Tencent) out of
# the "requests from people" figure.
CLOUD_PREFIXES = ('34.', '35.', '23.', '3.', '13.', '18.', '52.', '54.', '16.', '44.', '45.138.',
                  '146.103.', '146.59.', '146.70.', '139.99.', '149.56.', '157.245.', '64.70.115.',
                  '142.250.', '172.217.', '66.249.', '40.77.', '2a01:4f8', '2001:41d0', '2a06:',
                  '2402:1f00', '203.205.', '8.230.', '32.18', '100.5', '100.58', '106.219.',
                  '151.241.', '103.4.', '57.131.', '59.14.', '133.242.', '80.47.')

def is_cloud(ip):
    return any(ip.startswith(p) for p in CLOUD_PREFIXES)

MACHINE_IP_THRESHOLD = 200      # requests from a single IP in a single day
MACHINE_UA_SHARE = 0.5          # one user agent carrying more than half the day's counted requests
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
    low = (ua or '').strip().lower()
    # a bare "Mozilla/5.0" with no browser tokens is a script, never a reader
    if low in ('mozilla/5.0', 'mozilla'):
        return 'tooling'
    if any(m in low for m in OURS_MARKERS):
        return 'ours'
    if any(m in low for m in TOOLING_MARKERS):
        return 'tooling'
    if any(m in low for m in BOT_MARKERS):
        return 'bot'
    # a Mozilla-ish string with no browser version token is an unidentified client, not a reader.
    # On 2026-12-22 this was the single biggest unclassified block, so it is named instead of
    # being counted as people.
    if not re.search(r'(chrome/\d{2,3}|version/\d+\.\d+|firefox/\d+|edg/\d+|safari/\d+)', low):
        return 'unknown'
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


def machine_profile(ips, uas, counted):
    """How much of the day is one machine rather than an audience.

    Two independent signals, and we take the larger of the two because they usually describe the
    same traffic: a single IP over the threshold, or a single browser user agent carrying more than
    half of the day. The IP signal is converted to a share of the dimension total first, because the
    dimension rows and the daily request total are counted differently and adding them raw
    overstates the machine block. It is a union estimate, not an exact set - say so wherever it is
    published.
    """
    heavy = [x for x in ips if x['n'] > MACHINE_IP_THRESHOLD]
    ip_total = sum(x['n'] for x in ips) or 0
    heavy_requests = sum(x['n'] for x in heavy)
    heavy_share = (heavy_requests / ip_total) if ip_total else 0.0
    from_ips = round(heavy_share * counted) if counted else 0
    dominant = None
    for x in sorted(uas, key=lambda y: -y['n']):
        if bucket(x['v']) == 'human' and counted and x['n'] > MACHINE_UA_SHARE * counted:
            dominant = x
            break
    from_ua = dominant['n'] if dominant else 0
    signal = max(from_ips, from_ua)
    share = min(1.0, (signal / counted) if counted else 0.0)
    return {
        'requests': round(share * counted) if counted else signal,
        'share_of_counted': round(share, 3),
        'ip_threshold': MACHINE_IP_THRESHOLD,
        'ua_share_threshold': MACHINE_UA_SHARE,
        'heavy_ips': [{'ip': x['v'], 'requests': x['n']} for x in sorted(heavy, key=lambda y: -y['n'])[:5]],
        'heavy_ip_count': len(heavy),
        'heavy_ip_requests': heavy_requests,
        'heavy_ip_share_of_ip_total': round(heavy_share, 3),
        'dominant_ua': (dominant['v'][:90] if dominant else None),
        'dominant_ua_requests': from_ua,
        'note': 'union estimate: the larger of (share of requests coming from IPs over the threshold) '
                'and (requests from a single dominant browser user agent); not an exact set',
    }


def ip_histogram(ips, uniques):
    """How many requests each IP made: the shape of the traffic, not just its size.

    A visitor reads a few pages. Traffic that is 800 IPs at one request each is pass-through -
    a bot, a prefetch, a link scanner - and no user-agent filter can tell you that. The rows come
    back ordered by count, so any unique IP the API did not return is a one-request IP.
    """
    b = {'1': 0, '2-5': 0, '6-20': 0, '21+': 0}
    for x in ips:
        n = x['n']
        if n <= 1:
            b['1'] += 1
        elif n <= 5:
            b['2-5'] += 1
        elif n <= 20:
            b['6-20'] += 1
        else:
            b['21+'] += 1
    tail = max(0, (uniques or 0) - len(ips))
    b['1'] += tail
    b['tail_estimated'] = tail
    b['ips_seen_in_rows'] = len(ips)
    b['uniques'] = uniques
    return b


READ_FIRST = [
    'No number in this file is a visitor count except web_analytics.visits, and that one comes '
    'from Cloudflare Web Analytics (a JavaScript beacon), not from this script.',
    'human_strict is an ESTIMATE of requests from people. It is not a count of people, and it is '
    'the only traffic number here worth quoting.',
    'our_tooling_requests is us: never read it, or add it to anything, as traffic.',
]

UNITS = {
    'raw.requests': 'HTTP requests (any file: html, css, js, json, pdf). Bots and our tools included.',
    'raw.pageviews': 'HTML page views as counted by Cloudflare (requests, not people)',
    'raw.uniques': 'unique IP addresses for the day, bots included. An IP count, NOT visitors.',
    'our_tooling_requests': 'requests whose user agent is one of our own tools. Us, not an audience.',
    'human': 'requests that are not ours, not an HTTP client, not a known bot. An estimate, not a person count.',
    'human_strict': 'human minus the machine block. The number to quote, and still an ESTIMATE of requests, not people.',
    'machine': 'requests from IPs over 200/day, or from one browser user agent carrying more than half the day (union estimate)',
    'not_human.tooling': 'requests from generic HTTP clients: scanners and our own scripts',
    'not_human.bots_and_crawlers': 'requests from named crawlers and scanners. Search crawlers are wanted and must not be blocked.',
    'egypt_requests': 'HTTP requests from Egypt. A request count.',
    'egypt_breakdown.human_strict': 'Egypt requests that survive the same filter. An estimate, not people.',
    'ip_request_histogram': 'how many IPs made how many requests. The shape of the traffic, not a head count.',
    'referrers': 'requests by the referring site',
    'web_analytics.visits': 'Cloudflare Web Analytics visits: the ceiling. A crawler that runs no JavaScript never appears, but Cloudflare still flags some beacon hits as bot',
    'web_analytics.visits_not_flagged_bot': 'the visitor number to quote: Web Analytics visits that Cloudflare did not flag as bot. Still an estimate of browsers, not people',
}

CAVEAT = (
    'raw counts include our own tools and crawlers, so they are never an audience. '
    'human and human_strict are estimates built from user agent and IP behaviour, and they '
    'are request counts, not people. Quote human_strict for traffic, and quote '
    'web_analytics.visits for visitors; nothing else in this file is a visitor number. '
    'Search crawlers (Ahrefs, GPTBot, Bing, Yandex) count as not-human but must not be blocked. '
    'No figure here is produced by subtracting an IP count from another count: that subtraction '
    'was removed on 2026-12-22 because it left the heavy IPs requests in place.'
)


def web_analytics(site):
    """Web Analytics (RUM) visits: the only count here that is a visitor, not a request.

    A crawler that runs no JavaScript never appears in this number. The split (browser, OS,
    device, referrer host) tells us how much of it is our own headless tooling.
    """
    wa = site.get('web_analytics') or {}
    if wa.get('visits') is None:
        return {'available': False,
                'reason': 'no Web Analytics (RUM) rows for this day' if not wa.get('error') else wa.get('error')}
    split = site.get('web_analytics_split') or {}
    bot_rows = split.get('bot') or []
    flagged = sum(int(x.get('visits') or 0) for x in bot_rows if str(x.get('v')) == '1')
    not_flagged = sum(int(x.get('visits') or 0) for x in bot_rows if str(x.get('v')) == '0')
    return {'available': True,
            'visits': wa.get('visits'),
            'visits_flagged_bot': flagged if bot_rows else None,
            'visits_not_flagged_bot': not_flagged if bot_rows else None,
            'pageviews': wa.get('pageviews'),
            'site_tag': wa.get('site_tag'),
            'source': 'Cloudflare Web Analytics (RUM, JavaScript beacon)',
            'note': ('only browsers that executed the beacon appear, and Cloudflare still flags some '
                     'of those as bot - on 2026-12-25 that was 20 of yallarussi\'s 23 visits, so quote '
                     'visits_not_flagged_bot as the visitor number and visits as the ceiling'),
            'split': split}


def summarise(site):
    totals = (site.get('totals') or [{}])[0] or {}
    s = totals.get('sum') or {}
    u = totals.get('uniq') or {}
    uas = site.get('user_agents') or []
    counted = sum(x['n'] for x in uas)
    sums = {'ours': 0, 'tooling': 0, 'bot': 0, 'human': 0, 'unknown': 0}
    for x in uas:
        sums[bucket(x['v'])] += x['n']
    egypt = sum(x['n'] for x in (site.get('countries') or []) if x['v'] == 'EG')
    top_pages = [{'path': x['v'], 'count': x['n']}
                 for x in (site.get('paths') or []) if not is_noise(x['v'])][:3]
    top_ours = sorted([x for x in uas if bucket(x['v']) == 'ours'], key=lambda x: -x['n'])[:5]

    # Egypt only: the same four buckets, so the audience number can never hide a bot
    eg_uas = site.get('eg_user_agents') or []
    eg_sum = {'ours': 0, 'tooling': 0, 'bot': 0, 'human': 0, 'unknown': 0}
    for x in eg_uas:
        eg_sum[bucket(x['v'])] += x['n']
    eg_ips = site.get('eg_ips') or []

    # Referrers: who sent people. The zone HTTP dimension is not on this plan - clientRefererHost
    # answers "zone ... does not have access to the field" (checked 2026-12-26) - and a request-level
    # referrer would not explain visits anyway. The Web Analytics split carries refererHost in the
    # same dataset as the visit count, so the unit here is visits and it answers "where did the
    # visits come from" rather than "what linked to a request".
    split = (site.get('web_analytics_split') or {}).get('referer_host') or []
    refs = [{'host': (x.get('v') or ''), 'visits': x.get('visits') or 0, 'loads': x.get('n') or 0}
            for x in split]
    direct = sum(x['visits'] for x in refs if not x['host'].strip())
    search = sum(x['visits'] for x in refs if any(k in x['host'].lower() for k in SEARCH_REFERRERS))
    social = sum(x['visits'] for x in refs if any(k in x['host'].lower() for k in SOCIAL_REFERRERS))
    other = [{'referer': x['host'], 'visits': x['visits'], 'loads': x['loads']} for x in refs
             if x['host'].strip()
             and not any(k in x['host'].lower() for k in SEARCH_REFERRERS + SOCIAL_REFERRERS)][:5]
    referers = ({'available': True, 'unit': 'visits',
                 'source': 'Cloudflare Web Analytics (RUM) refererHost',
                 'direct': direct, 'search_engines': search,
                 'social': social, 'other': other} if refs else
                {'available': False,
                 'reason': site.get('referer_error') or
                           'no Web Analytics rows for this day, so there is no referrer split'})
    machine = machine_profile(site.get('ips') or [], uas, counted)
    # human_strict: a DIRECT count when the dump carries IP x user-agent pairs, so it is not a
    # scaled estimate that can collapse to 0. Falls back to the old scaling only when the pairs
    # are missing, and says which method produced the number.
    pairs = site.get('ip_ua') or []
    heavy_set = {x['ip'] for x in (machine.get('heavy_ips') or [])}
    if pairs:
        human_strict = sum(x['n'] for x in pairs
                           if bucket(x['ua']) == 'human' and x['ip'] not in heavy_set
                           and not is_cloud(x['ip']))
        strict_method = ('direct count: requests whose user agent is a real browser, not ours, not a client, '
                         'not a bot, and whose IP is neither in the heavy block nor in a cloud/proxy range')
    else:
        human_strict = max(0, round(sums['human'] * (1 - machine['share_of_counted'])))
        strict_method = ('estimate: human requests scaled down by the machine share. '
                         'No IP x user-agent pairs in this dump.')
    machine['requests_of_raw'] = round(machine['share_of_counted'] * (s.get('requests') or 0))
    eg_machine = machine_profile(eg_ips, eg_uas, sum(x['n'] for x in eg_uas))
    eg_machine['requests_of_raw'] = round(eg_machine['share_of_counted'] * egypt)
    return {
        'raw': {'uniques': u.get('uniques'), 'pageviews': s.get('pageViews'),
                'requests': s.get('requests'), 'bytes': s.get('bytes')},
        'our_tooling_requests': sums['ours'],
        'human': sums['human'],
        'human_strict': human_strict,
        'human_strict_method': strict_method,
        'ip_ua_pairs': len(pairs),
        'machine': machine,
        'not_human': {'tooling': sums['tooling'], 'bots_and_crawlers': sums['bot']},
        'unclassified_requests': sums['unknown'],
        'counted_requests': counted,
        'egypt_requests': egypt,
        'egypt_breakdown': {'our_tooling_requests': eg_sum['ours'], 'tooling': eg_sum['tooling'],
                            'bots': eg_sum['bot'], 'human': eg_sum['human'],
                            'machine': eg_machine['requests'],
                            'human_strict': max(0, round(eg_sum['human'] * (1 - eg_machine['share_of_counted']))),
                            'machine_detail': eg_machine,
                            'distinct_ips_seen': len(eg_ips)},
        'referrers': referers,
        'countries': {x['v']: x['n'] for x in (site.get('countries') or [])},
        'ip_request_histogram': ip_histogram(site.get('ips') or [], u.get('uniques')),
        'top_pages': top_pages,
        'top_our_agents': [{'agent': x['v'][:60], 'requests': x['n']} for x in top_ours],
        'web_analytics': web_analytics(site),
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
           'read_first': READ_FIRST,
           'units': UNITS,
           'caveat': CAVEAT,
           'source': source,
           'sites': {name: summarise(site) for name, site in dump['sites'].items()}}

    # Properties that are not a Cloudflare zone: a Pages project has no zone, so it never appears in
    # the per-zone dump and its visits are invisible to every report that says "the three sites".
    # QuickKit is live, carries no ads, and is kept out of the index on purpose until launch day.
    for name, rec in (dump.get('pages_sites') or {}).items():
        wa = rec.get('web_analytics') or {}
        out['sites'][name] = {
            'kind': 'pages',
            'source': 'Cloudflare Web Analytics (RUM) only - a Pages project has no zone',
            'web_analytics': {
                'available': wa.get('visits') is not None,
                'visits': wa.get('visits'),
                'pageviews': wa.get('pageviews'),
                'source': 'Cloudflare Web Analytics (RUM, JavaScript beacon, bots excluded)',
                'note': 'no zone: there is no request count for this property, only beacon pageviews',
            },
            'raw': {'requests': None},
            'headline': ('%d Web Analytics visits (the only number a Pages project has; no request '
                         'counts, no zone)' % (wa.get('visits') or 0)) if wa.get('visits') is not None
                        else 'Web Analytics: no rows recorded for this day (no zone: no request counts either)',
        }
    MONTHLY_TARGET = 1000000  # the goal: a million visits a month
    for name, rec in out['sites'].items():
        if rec.get('kind') == 'pages':
            continue  # no zone, so no request counts to compare with a monthly target
        per_day_needed = MONTHLY_TARGET / 30.0
        hs = rec.get('human_strict') or 0
        rec['gap_to_monthly_target'] = {
            'target_visits_per_month': MONTHLY_TARGET,
            'per_day_needed': round(per_day_needed),
            'human_strict_per_day': hs,
            'multiple_needed': (round(per_day_needed / hs, 1) if hs else None),
            'note': 'visits are not requests; this compares the goal with the strictest daily request '
                    'count we trust, so the multiple is a floor, not a forecast',
        }

    for rec in out['sites'].values():
        if rec.get('kind') == 'pages':
            continue  # headline already written from the only number a Pages project has
        req = rec['raw']['requests'] or 0
        direct = str(rec.get('human_strict_method') or '').startswith('direct')
        hs_label = ('human_strict %d requests from people (a request count, not a person count)'
                    if direct else
                    'human_strict estimate %d requests from people (an ESTIMATE, not a person count)')
        rec['headline'] = (
            '%d requests (bots and our own tools included) | %d of them are our own tooling, not traffic | '
            % (req, rec.get('our_tooling_requests') or 0)) + (hs_label % (rec.get('human_strict') or 0))
        if (rec.get('human_strict') or 0) == 0 and (rec.get('human') or 0) > 0 and not direct:
            rec['headline'] += (' | human_strict is 0 here because every human-classified request came from the '
                                'heavy-IP block: that is a filter artefact, NOT evidence that nobody visited')
        wa = rec.get('web_analytics') or {}
        if wa.get('available'):
            if wa.get('visits_not_flagged_bot') is not None:
                rec['headline'] += (' | Web Analytics visits %d, of which Cloudflare flags %d as bot - '
                                    'quote %d as the visitor number'
                                    % (wa.get('visits') or 0, wa.get('visits_flagged_bot') or 0,
                                       wa.get('visits_not_flagged_bot') or 0))
            else:
                rec['headline'] += ' | Web Analytics visits %d (the only visitor count here)' % (wa.get('visits') or 0)
        else:
            rec['headline'] += ' | Web Analytics visits: none recorded for this day'
    for rec in out['sites'].values():
        if rec.get('kind') == 'pages':
            rec['new_countries'] = []
            continue
        rec['new_countries'] = sorted(set((rec.get('countries') or {}).keys()) - seen_countries) if seen_countries else []
    os.makedirs('numbers', exist_ok=True)
    blob = json.dumps(out, ensure_ascii=False, indent=1)
    open(os.path.join('numbers', f'{day}.json'), 'w', encoding='utf-8').write(blob + '\n')
    open(os.path.join('numbers', 'latest.json'), 'w', encoding='utf-8').write(blob + '\n')
    print(blob)
    return 0


if __name__ == '__main__':
    sys.exit(main())
