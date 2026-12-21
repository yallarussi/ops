#!/usr/bin/env python3
"""How many IPs came back on another day: the difference between an audience and pass-through.

Reads the dump from scripts/returning-ips.js and writes numbers/<end>-returning.json.

    python3 scripts/returning-ips.py --dump returning.json [--write]

An IP seen on one day is traffic. An IP seen on two or more different days in the window is
someone who came back - the only growth number here that a single-day request count cannot fake.
The dump is capped at 500 IPs per day, so this counts returning IPs among the busiest ones; say so
wherever the number is published.
"""
import argparse, json, os


def summarise(days):
    seen = {}
    per_day = {}
    for day, rows in sorted(days.items()):
        if isinstance(rows, dict) and rows.get('error'):
            continue
        per_day[day] = len(rows)
        for r in rows:
            seen.setdefault(r['ip'], set()).add(day)
    returning = {ip: len(d) for ip, d in seen.items() if len(d) >= 2}
    hist = {}
    for n in returning.values():
        hist[str(n)] = hist.get(str(n), 0) + 1
    total_days = len(per_day)
    return {
        'days_covered': total_days,
        'ips_seen_at_least_once': len(seen),
        'returning_ips': len(returning),
        'returning_share': round(len(returning) / len(seen), 3) if seen else 0.0,
        'returning_by_days_seen': dict(sorted(hist.items(), key=lambda kv: int(kv[0]))),
        'per_day_ip_rows': per_day,
        'note': 'the dump holds at most 500 IPs per day, so this is returning IPs among the busiest '
                'ones; it is a floor, not a total',
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--dump', required=True)
    ap.add_argument('--write', action='store_true')
    a = ap.parse_args()
    d = json.load(open(a.dump, encoding='utf-8'))
    out = {'end': d['end'], 'days': d['days'], 'sites': {}}
    for site, days in d['sites'].items():
        out['sites'][site] = summarise(days)
    for site, r in out['sites'].items():
        print(f"{site}: {r['returning_ips']} returning IPs of {r['ips_seen_at_least_once']} seen "
              f"({r['returning_share']*100:.1f}%) over {r['days_covered']} days")
    if a.write:
        os.makedirs('numbers', exist_ok=True)
        path = f"numbers/{d['end']}-returning.json"
        json.dump(out, open(path, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        print('wrote', path)


if __name__ == '__main__':
    main()
