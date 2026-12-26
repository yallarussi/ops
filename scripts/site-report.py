#!/usr/bin/env python3
"""Print the day's numbers as ready-to-send lines, with the unit on every number.

Why: numbers/<day>.json is correct but nobody reads JSON in a report. This prints the same
figures as sentences that cannot be misread: requests are called requests, our own tooling is
named as ours, and the only visitor number is Web Analytics.

Usage:
    python3 scripts/site-report.py                 # numbers/latest.json
    python3 scripts/site-report.py 2026-12-21      # numbers/2026-12-21.json
    python3 scripts/site-report.py path/to.json
"""
import json
import os
import sys


def load(arg):
    if arg and arg.endswith('.json'):
        return arg
    day = arg or 'latest'
    return os.path.join('numbers', day + '.json')


def human_line(rec):
    """The one line that can go into a report without further editing."""
    return rec.get('headline') or 'no headline in this file'


def extra_lines(rec):
    out = []
    nh = rec.get('not_human') or {}
    if nh:
        out.append('  not people: %d requests from generic clients and scanners, %d from named crawlers '
                   '(crawlers are wanted and must not be blocked)'
                   % (nh.get('tooling') or 0, nh.get('bots_and_crawlers') or 0))
    ref = rec.get('referrers') or {}
    if ref.get('available'):
        unit = ref.get('unit') or 'requests'
        out.append('  referrers (%s, source: %s): direct %d, search engines %d, social %d'
                   % (unit, ref.get('source') or 'not stated',
                      ref.get('direct') or 0, ref.get('search_engines') or 0, ref.get('social') or 0))
        for o in (ref.get('other') or [])[:3]:
            out.append('    other: %s %d %s' % (o.get('referer'), o.get('visits') or 0, unit))
    else:
        out.append('  referrers: not available (%s)' % (ref.get('reason') or 'unknown reason'))
    pages = rec.get('top_pages') or []
    if pages:
        out.append('  top pages (requests): ' + ', '.join('%s %d' % (p['path'], p['count']) for p in pages))
    return out


def gsc_block(day):
    """Google clicks first: the only traffic number our own checks cannot pollute.

    Every figure prints with its source, its time range and its scope, because a number
    without those three is a claim nobody can check.
    """
    path = os.path.join('numbers', '%s-gsc.json' % day)
    if not os.path.exists(path):
        # fall back to the newest reading we have, and say which day it is
        cands = sorted(f for f in os.listdir('numbers') if f.endswith('-gsc.json'))
        path = os.path.join('numbers', cands[-1]) if cands else ''
    if not path or not os.path.exists(path):
        print()
        print('Google clicks: not measured for this day (no numbers/%s-gsc.json).' % day)
        print('  A site with no Search Console property is NOT zero clicks; it is unmeasured.')
        return
    g = json.load(open(path, encoding='utf-8'))
    print()
    print('Google clicks (source: %s)' % g.get('source'))
    if os.path.basename(path) != '%s-gsc.json' % day:
        print('  NOTE: this reading is from %s, not from the report day.' % os.path.basename(path).replace('-gsc.json',''))
    print('  range: selector %s, data actually covers %s' % (g.get('range_selector'), g.get('data_actually_covers')))
    for site, v in (g.get('sites') or {}).items():
        if v.get('state') == 'not measured':
            print('  %-18s NOT MEASURED - %s' % (site, v.get('why')))
        else:
            pct = (v.get('ctr') or 0) * 100
            # 0.4% and 0% are different claims; never round a real rate down to zero
            pct_s = ('%.1f' % pct) if pct < 1 else ('%.0f' % pct)
            print('  %-18s %d clicks, %d impressions, CTR %s%% | scope: %s'
                  % (site, v.get('clicks') or 0, v.get('impressions') or 0,
                     pct_s, v.get('scope')))


def main():
    arg = sys.argv[1] if len(sys.argv) > 1 else None
    path = load(arg)
    if not os.path.exists(path):
        print('missing file: %s' % path)
        return 2
    d = json.load(open(path, encoding='utf-8'))
    print('== %s ==' % d.get('date'))
    gsc_block(d.get('date'))
    print()
    print('Cloudflare requests and Web Analytics (source: %s)' % d.get('source'))
    for site, rec in (d.get('sites') or {}).items():
        print()
        print(site)
        print('  ' + human_line(rec))
        if rec.get('kind') == 'pages':
            continue  # a Pages project has no zone: no referrers, no paths, no request counts
        for line in extra_lines(rec):
            print(line)
    hum = path.replace('.json', '-humans.json')
    if os.path.exists(hum):
        h = json.load(open(hum, encoding='utf-8'))
        print()
        print('people, by behaviour (IP counts, not visitors):')
        for site, s in (h.get('sites') or {}).items():
            # two shapes exist: human-ips.js writes a 'stage' block, the migrated files are flat
            st = s.get('stage') or {}
            two = st.get('two_minutes_two_paths', s.get('ips_two_minutes_two_paths'))
            passed = st.get('human_pace', s.get('passed'))
            print('  %s: %d IPs made 2+ page views in 2+ minutes; %d survived the tooling, bot, cloud '
                  'and pace filters' % (site, two or 0, passed or 0))
        reading = h.get('reading') or {}
        if reading.get('looks_like_a_person_in_egypt'):
            print('  read as people: ' + ', '.join(reading['looks_like_a_person_in_egypt']))
    print()
    print('reminder: every number above carries its source, its range and its scope. A traffic number')
    print('without all three is noise. Google clicks are the cleanest signal; Web Analytics is a ceiling')
    print('because our own checks add visits to it; everything else is requests or IPs, never visitors.')
    return 0


if __name__ == '__main__':
    sys.exit(main())
