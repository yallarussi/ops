#!/usr/bin/env python3
"""Page depth per IP: did anyone actually read, or did one page load and they left?

Reads the dump from scripts/ip-pages.js and prints (and optionally writes) the shape.
An IP that opened one page and left is a search result, not a reader. Assets are ignored.
"""
import argparse, json, os

NOISE_EXT = ('.css', '.js', '.mjs', '.png', '.jpg', '.jpeg', '.webp', '.svg', '.ico', '.woff',
             '.woff2', '.ttf', '.webmanifest', '.xml', '.txt', '.map', '.json', '.pdf', '.mp3')
NOISE_PREFIX = ('/cdn-cgi', '/.well-known', '/assets/', '/_next/')


def is_page(p):
    if not p:
        return False
    if p.startswith(NOISE_PREFIX):
        return False
    return not p.lower().endswith(NOISE_EXT)


def summarise(pairs):
    pages = {}
    for x in pairs:
        if not is_page(x['path']):
            continue
        pages.setdefault(x['ip'], set()).add(x['path'])
    depth = {'1': 0, '2-3': 0, '4+': 0}
    for ip, ps in pages.items():
        n = len(ps)
        if n <= 1:
            depth['1'] += 1
        elif n <= 3:
            depth['2-3'] += 1
        else:
            depth['4+'] += 1
    total = len(pages)
    readers = depth['2-3'] + depth['4+']
    return {
        'ips_with_a_page': total,
        'one_page_and_gone': depth['1'],
        'read_two_or_more': readers,
        'read_share': round(readers / total, 3) if total else 0.0,
        'depth_histogram': depth,
        'note': 'counted from the top 1000 IP+path rows of the day, assets excluded; a floor, not a total',
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--dump', required=True)
    ap.add_argument('--write', action='store_true')
    ap.add_argument('--machine-ips', default='', help='numbers/<day>-heavy-ips.json whose IPs are dropped first')
    a = ap.parse_args()
    d = json.load(open(a.dump, encoding='utf-8'))
    drop = set()
    if a.machine_ips and os.path.exists(a.machine_ips):
        h = json.load(open(a.machine_ips, encoding='utf-8'))
        drop = {x['ip'] for x in h.get('heavy_ips_detail', [])}
        print(f'dropping {len(drop)} known machine IPs before counting page depth')
    out = {'day': d['day'], 'sites': {}}
    for site, rec in d['sites'].items():
        if rec.get('error'):
            out['sites'][site] = {'error': rec['error']}
            continue
        pairs = [x for x in rec['pairs'] if x['ip'] not in drop]
        out['sites'][site] = summarise(pairs)
    for site, r in out['sites'].items():
        if r.get('error'):
            print(f'{site}: ERROR {r["error"]}')
            continue
        print(f"{site}: {r['read_two_or_more']} of {r['ips_with_a_page']} IPs read two or more pages "
              f"({r['read_share']*100:.1f}%), {r['one_page_and_gone']} opened one page and left")
    if a.write:
        os.makedirs('numbers', exist_ok=True)
        path = f"numbers/{d['day']}-page-depth.json"
        json.dump(out, open(path, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        print('wrote', path)


if __name__ == '__main__':
    main()
