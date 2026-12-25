#!/usr/bin/env python3
"""Which pages already show up in Google and get nothing for it?

Search Console answers one question nobody asks it: of the pages that already appear in results,
which ones are close enough that a better title wins, and which ones appear a lot and get no clicks
at all. Writing a new page takes months. Rewriting a title on a page in position 8-15 shows up in
about a week. This script finds those pages.

It reads the CSV that Search Console exports from the Performance report (Pages tab, or Queries
with --kind queries) and prints two lists, both sorted by impressions, because a page with 200
impressions and no clicks matters more than a page with 5:

  1. impressions but zero clicks  - the title is not making anyone click
  2. average position 8 to 15     - near page one, where a title change moves the needle

    python3 scripts/gsc-titles.py export.csv \
        --source "Search Console, Performance, Pages tab, exported" \
        --range "2026-12-18..2026-12-23" --scope "sc-domain:emtehanaty.com"

    python3 scripts/gsc-titles.py export.csv --kind queries --top 30 --json

Every number it prints is carried with the source, range and scope you give it, because a ranking
without them is not a fact. If you leave them out the report says so in the header instead of
pretending.

This does not talk to Google. The API needs OAuth credentials this environment does not have
(https://searchconsole.googleapis.com/... answers 401 without them), so the export is manual until
somebody sets that up.
"""
import argparse
import csv
import io
import json
import re
import sys

# Search Console exports the header in the interface's language.
HEADERS = {
    'en': ['top pages', 'clicks', 'impressions', 'ctr', 'position'],
    'ar': ['أهم الصفحات', 'النقرات', 'مرات الظهور', 'نسبة النقر إلى الظهور', 'الموضع'],
    'en_q': ['top queries', 'clicks', 'impressions', 'ctr', 'position'],
    'ar_q': ['أهم طلبات البحث', 'النقرات', 'مرات الظهور', 'نسبة النقر إلى الظهور', 'الموضع'],
}
NUM = re.compile(r'-?\d+(?:[.,]\d+)?')


def to_num(cell):
    """'1,234' -> 1234.0, '2.5%' -> 2.5, '8,3' -> 8.3, '' -> 0.0"""
    if cell is None:
        return 0.0
    s = str(cell).strip().replace('\u00a0', ' ').replace('%', '')
    if not s:
        return 0.0
    # a comma is a thousands separator when it is followed by exactly three digits at the end
    if re.search(r',\d{3}$', s) and '.' not in s:
        s = s.replace(',', '')
    else:
        s = s.replace(',', '.')
    m = NUM.search(s)
    return float(m.group(0)) if m else 0.0


def read_rows(path):
    raw = open(path, 'rb').read()
    for enc in ('utf-8-sig', 'utf-8', 'cp1256'):
        try:
            text = raw.decode(enc)
            break
        except UnicodeDecodeError:
            continue
    else:
        raise SystemExit('could not decode %s' % path)
    # Search Console puts a title line above the header in some exports
    lines = [ln for ln in text.splitlines() if ln.strip()]
    start = 0
    for i, ln in enumerate(lines[:5]):
        low = ln.lower()
        if any(h in low for h in ('clicks', 'النقرات')):
            start = i
            break
    return list(csv.reader(io.StringIO('\n'.join(lines[start:]))))


def normalise(rows, kind):
    """Return [(label, clicks, impressions, ctr, position)] from whatever header came back."""
    if not rows:
        raise SystemExit('empty file')
    header = [h.strip().lower() for h in rows[0]]
    wanted = HEADERS['ar' if any('النقرات' in h for h in header) else 'en']
    if kind == 'queries':
        wanted = HEADERS['ar_q' if any('النقرات' in h for h in header) else 'en_q']
    missing = [w for w in wanted if w not in header]
    if missing:
        raise SystemExit('this does not look like a Search Console export: missing %s\nheader was: %s'
                         % (missing, rows[0]))
    idx = [header.index(w) for w in wanted]
    out = []
    for r in rows[1:]:
        if len(r) < 5 or not r[idx[0]].strip():
            continue
        out.append((r[idx[0]].strip(), to_num(r[idx[1]]), to_num(r[idx[2]]),
                    to_num(r[idx[3]]), to_num(r[idx[4]])))
    return out


def report(rows, top, kind, source, rng, scope):
    zero = [r for r in rows if r[2] > 0 and r[1] == 0]
    zero.sort(key=lambda r: -r[2])
    near = [r for r in rows if 8.0 <= r[4] <= 15.0]
    near.sort(key=lambda r: -r[2])
    total_imp = sum(r[2] for r in rows)
    total_clicks = sum(r[1] for r in rows)
    site_ctr = (total_clicks / total_imp) if total_imp else 0.0
    # The sharper target, found on real data on 2026-12-25: the pages that already get impressions
    # are not the ones with zero clicks - they are the ones whose CTR sits far under the site's own
    # average. /dates/ had 128 impressions and 1 click (0.8%) while the site averaged 4%.
    weak = [r for r in rows if r[2] >= 30 and (r[1] / r[2]) < (site_ctr / 2.0)]
    weak.sort(key=lambda r: -r[2])
    out = {
        'source': source or 'NOT STATED',
        'range': rng or 'NOT STATED',
        'scope': scope or 'NOT STATED',
        'kind': kind,
        'rows': len(rows),
        'total_impressions': int(total_imp),
        'total_clicks': int(total_clicks),
        'zero_click_pages': [{'label': r[0], 'impressions': int(r[2]), 'position': r[4]}
                             for r in zero[:top]],
        'zero_click_count': len(zero),
        'zero_click_impressions': int(sum(r[2] for r in zero)),
        'near_page_one': [{'label': r[0], 'impressions': int(r[2]), 'clicks': int(r[1]),
                           'position': r[4]} for r in near[:top]],
        'near_page_one_count': len(near),
        'site_ctr': round(site_ctr, 4),
        'weak_ctr': [{'label': r[0], 'impressions': int(r[2]), 'clicks': int(r[1]),
                      'ctr': round(r[1] / r[2], 4)} for r in weak[:top]],
        'weak_ctr_count': len(weak),
    }
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('csv')
    ap.add_argument('--kind', choices=['pages', 'queries'], default='pages')
    ap.add_argument('--top', type=int, default=20)
    ap.add_argument('--source', default='')
    ap.add_argument('--range', dest='rng', default='')
    ap.add_argument('--scope', default='')
    ap.add_argument('--json', action='store_true')
    a = ap.parse_args()

    rows = normalise(read_rows(a.csv), a.kind)
    out = report(rows, a.top, a.kind, a.source, a.rng, a.scope)

    if a.json:
        print(json.dumps(out, ensure_ascii=False, indent=1))
        return 0

    label = 'page' if a.kind == 'pages' else 'query'

    def plural(n, word):
        return '%d %s%s' % (n, word, '' if n == 1 else 's')

    print('%s report | source: %s | range: %s | scope: %s'
          % (label, out['source'], out['range'], out['scope']))
    print('%s, %d impressions, %d clicks' % (plural(out['rows'], label), out['total_impressions'],
                                             out['total_clicks']))
    print()
    print('1. Impressions with zero clicks: %s carrying %d impressions'
          % (plural(out['zero_click_count'], label), out['zero_click_impressions']))
    print('   (the title is not making anyone click; rewrite these first)')
    for r in out['zero_click_pages']:
        print('   %6d impr  pos %5.1f  %s' % (r['impressions'], r['position'], r['label']))
    if out['zero_click_count'] > len(out['zero_click_pages']):
        print('   ... and %d more' % (out['zero_click_count'] - len(out['zero_click_pages'])))
    print()
    print('2. Position 8 to 15: %s' % plural(out['near_page_one_count'], label))
    print('   (near page one; a better title moves these, and they already rank)')
    for r in out['near_page_one']:
        print('   %6d impr  %4d clicks  pos %5.1f  %s'
              % (r['impressions'], r['clicks'], r['position'], r['label']))
    if out['near_page_one_count'] > len(out['near_page_one']):
        print('   ... and %d more' % (out['near_page_one_count'] - len(out['near_page_one'])))
    print()
    print('3. At least 30 impressions and less than half the site average CTR (%s%%): %s'
          % (round(out['site_ctr'] * 100, 1), plural(out['weak_ctr_count'], label)))
    print('   (these already appear; the title is wasting the appearance)')
    for r in out['weak_ctr']:
        print('   %6d impr  %4d clicks  CTR %4.1f%%  %s'
              % (r['impressions'], r['clicks'], r['ctr'] * 100, r['label']))
    print()
    print('a position is an average: 8.0 means the page usually sits at the top of page two')
    return 0


if __name__ == '__main__':
    sys.exit(main())
