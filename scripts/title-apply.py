#!/usr/bin/env python3
"""Write a publish list of titles into a build directory, and refuse when a page has moved on.

The titles live in one place: the rewrite list the emtehanaty deploy lane publishes from. This is
not a second copy of that list and it does not ship one. It reads the list you point it at and
applies it to the built HTML, so a row can land with the next publish instead of waiting for
someone to hand-edit five pages.

Each row carries the title it expects to find, and that is the whole safety property: if the build
has moved on and the old title is gone, the row reports MISMATCH and the run fails rather than
overwriting whatever is there now. A row that already carries the new title reports ALREADY.

    python3 scripts/title-apply.py /tmp/emt-preview --csv path/to/title-rewrite.csv
    python3 scripts/title-apply.py /tmp/emt-preview --csv path/to/title-rewrite.csv --write
    python3 scripts/title-apply.py --self-test

Exit 0 when every row applied or was already applied; exit 1 on a missing page or a mismatch.
"""
import argparse
import csv
import html
import os
import re
import sys
import tempfile

TITLE = re.compile(r'<title[^>]*>(.*?)</title>', re.I | re.S)
OG = re.compile(r'(<meta[^>]+property=["\']og:title["\'][^>]+content=["\'])(.*?)(["\'])', re.I | re.S)


def rows(path):
    out = []
    with open(path, encoding='utf-8') as f:
        for row in csv.reader(f):
            if not row or row[0].lstrip().startswith('#') or len(row) < 3:
                continue
            out.append((row[0].strip(), row[1].strip(), row[2].strip()))
    return out


def apply_one(build, path, old, new, write):
    f = os.path.join(build, path.strip('/'), 'index.html')
    if not os.path.isfile(f):
        return 'MISSING', f
    body = open(f, encoding='utf-8').read()
    m = TITLE.search(body)
    if not m:
        return 'NO-TITLE', f
    current = html.unescape(m.group(1).strip())
    if current == new:
        return 'ALREADY', f
    if current != old:
        return 'MISMATCH', f'{f}\n      found: {current[:90]}'
    if write:
        body = TITLE.sub(lambda _: f'<title>{new}</title>', body, count=1)
        body = OG.sub(lambda mm: mm.group(1) + new + mm.group(3), body, count=1)
        open(f, 'w', encoding='utf-8').write(body)
    return 'APPLIED' if write else 'WOULD-APPLY', f


def run(build, write, path):
    bad = 0
    for p, old, new in rows(path):
        state, detail = apply_one(build, p, old, new, write)
        if state in ('MISSING', 'MISMATCH', 'NO-TITLE'):
            bad += 1
        print(f'  {state:12s} {p}')
        if state in ('MISMATCH', 'NO-TITLE'):
            print(f'      {detail}')
    print(f'  {len(rows(path))} rows · {bad} not applied')
    return 1 if bad else 0


def self_test():
    ok = True
    d = tempfile.mkdtemp()
    page = os.path.join(d, 'special-needs', 'integration', 'g1s')
    os.makedirs(page)
    f = os.path.join(page, 'index.html')
    old = 'امتحانات دمج — الأول الثانوي | امتحاناتي'
    new = 'مواصفات امتحانات دمج — الأول الثانوي ٢٠٢٧ | امتحاناتي'
    open(f, 'w', encoding='utf-8').write(
        f'<html><head><title>{old}</title>'
        f'<meta property="og:title" content="{old}"></head><body>x</body></html>')
    csvp = os.path.join(d, 'r.csv')
    open(csvp, 'w', encoding='utf-8').write(f'/special-needs/integration/g1s/,{old},{new}\n')
    # dry run must not touch the file
    run(d, False, csvp)
    if new in open(f, encoding='utf-8').read():
        ok = False
        print('  self-test WRONG dry run wrote the file')
    else:
        print('  self-test ok    dry run leaves the build alone')
    # write must replace both <title> and og:title
    rc = run(d, True, csvp)
    body = open(f, encoding='utf-8').read()
    if rc != 0 or f'<title>{new}</title>' not in body or f'content="{new}"' not in body:
        ok = False
        print('  self-test WRONG write did not replace title and og:title')
    else:
        print('  self-test ok    write replaces <title> and og:title')
    # a second run must say ALREADY and succeed
    rc = run(d, True, csvp)
    if rc != 0:
        ok = False
        print('  self-test WRONG a second run did not report ALREADY')
    else:
        print('  self-test ok    a second run is ALREADY, not a rewrite')
    # a build that moved on must be a MISMATCH, not an overwrite
    open(f, 'w', encoding='utf-8').write('<html><head><title>عنوان تاني خالص</title></head></html>')
    rc = run(d, True, csvp)
    if rc == 0:
        ok = False
        print('  self-test WRONG a moved-on page was overwritten instead of failing')
    else:
        print('  self-test ok    a moved-on page is a MISMATCH and the run fails')
    return 0 if ok else 1


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('build', nargs='?', help='build directory, e.g. /tmp/emt-preview')
    ap.add_argument('--write', action='store_true')
    ap.add_argument('--csv', required=False, help='the publish list to apply (required)')
    ap.add_argument('--self-test', action='store_true')
    a = ap.parse_args()
    if a.self_test:
        return self_test()
    if not a.build or not a.csv:
        ap.error('a build directory and --csv are required unless --self-test')
    print(f'title-apply: {len(rows(a.csv))} rows from {a.csv} against {a.build}{" (write)" if a.write else " (dry run)"}')
    return run(a.build, a.write, a.csv)


if __name__ == '__main__':
    sys.exit(main())
