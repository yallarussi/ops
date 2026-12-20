#!/usr/bin/env python3
"""Put one Adsterra 300x250 unit into the emtehanaty .ad-inner slot, or take it out again.

The slot already exists on every page: <div class="ad-inner"><!-- ADSTERRA-SLOT: ... --></div>
inside a .ad-slot that the stylesheet keeps hidden until a <script> sits inside .ad-inner.
So filling it shows the slot, and removing the scripts hides it again — the revert is exact.

Usage:
    python3 scripts/ad-slot.py apply  <site-dir>
    python3 scripts/ad-slot.py revert <site-dir>
    python3 scripts/ad-slot.py check  <site-dir>

One unit per page only: atOptions is a global, two units break both.
The popunder unit is deliberately not installed.
"""
import os, re, sys

MARKER = 'ADSTERRA-SLOT'
AD_BLOCK = ('<script>\n'
            "  atOptions = { 'key' : '48ccd67ad2223a1a03cfc9fc9bf06224', 'format' : 'iframe', "
            "'height' : 250, 'width' : 300, 'params' : {} };\n"
            '</script>\n'
            '<script data-cfasync="false" src="https://bauval.org/22/48ccd67ad2223a1a03cfc9fc9bf06224"></script>')
CSS_LINE = '.ad-inner:not(:has(iframe)) { background: #f7f7f7; border: 1px solid #ececec; border-radius: 8px; }'
CSS_ANCHOR = re.compile(r'^\.ad-inner\{[^}]*\}\s*$', re.M)


def pages(root):
    for base, dirs, files in os.walk(root):
        for f in files:
            if f.endswith('.html'):
                yield os.path.join(base, f)


def stylesheets(root):
    for base, dirs, files in os.walk(root):
        for f in files:
            if f.endswith('.css'):
                yield os.path.join(base, f)


def apply(root):
    filled = already = missing = 0
    for p in pages(root):
        s = open(p, encoding='utf-8', errors='replace').read()
        if 'bauval.org/22/48ccd67ad2223a1a03cfc9fc9bf06224' in s:
            already += 1
            continue
        m = re.search(r'<div class="ad-inner">\s*<!--\s*' + MARKER + r'.*?-->\s*</div>', s, re.S)
        if not m:
            missing += 1
            continue
        s = s[:m.start()] + '<div class="ad-inner">' + AD_BLOCK + '</div>' + s[m.end():]
        open(p, 'w', encoding='utf-8').write(s)
        filled += 1
    css_done = 0
    for c in stylesheets(root):
        s = open(c, encoding='utf-8', errors='replace').read()
        if CSS_LINE in s:
            continue
        m = CSS_ANCHOR.search(s)
        if not m:
            continue
        s = s[:m.end()] + '\n' + CSS_LINE + s[m.end():]
        open(c, 'w', encoding='utf-8').write(s)
        css_done += 1
    print(f'filled: {filled}  already had it: {already}  no slot found: {missing}  css files updated: {css_done}')


def revert(root):
    removed = untouched = 0
    for p in pages(root):
        s = open(p, encoding='utf-8', errors='replace').read()
        if 'bauval.org/22/48ccd67ad2223a1a03cfc9fc9bf06224' not in s:
            untouched += 1
            continue
        s = re.sub(r'<div class="ad-inner">\s*<script>\s*atOptions[\s\S]*?</script>\s*'
                   r'<script data-cfasync="false" src="https://bauval\.org/22/'
                   r'48ccd67ad2223a1a03cfc9fc9bf06224"></script>\s*</div>',
                   '<div class="ad-inner"><!-- ' + MARKER + ': paste the atOptions script and the '
                   'bauval src script here, nothing else --></div>', s)
        open(p, 'w', encoding='utf-8').write(s)
        removed += 1
    css_done = 0
    for c in stylesheets(root):
        s = open(c, encoding='utf-8', errors='replace').read()
        if CSS_LINE not in s:
            continue
        s = s.replace('\n' + CSS_LINE, '')
        open(c, 'w', encoding='utf-8').write(s)
        css_done += 1
    print(f'reverted: {removed}  untouched: {untouched}  css files cleaned: {css_done}')


def check(root):
    total = with_ad = with_slot = with_comment = 0
    for p in pages(root):
        total += 1
        s = open(p, encoding='utf-8', errors='replace').read()
        if 'bauval.org/22/48ccd67ad2223a1a03cfc9fc9bf06224' in s:
            with_ad += 1
        if 'class="ad-inner"' in s:
            with_slot += 1
        if MARKER in s:
            with_comment += 1
    css = sum(1 for c in stylesheets(root) if CSS_LINE in open(c, encoding='utf-8', errors='replace').read())
    print(f'pages: {total}  with .ad-inner: {with_slot}  with ad loader: {with_ad}  '
          f'with placeholder comment: {with_comment}  css with the grey-surface rule: {css}')
    if with_ad > 1 * total:
        print('WARNING: more ad loaders than pages — one unit per page only')


if __name__ == '__main__':
    if len(sys.argv) != 3 or sys.argv[1] not in ('apply', 'revert', 'check'):
        print(__doc__)
        sys.exit(2)
    {'apply': apply, 'revert': revert, 'check': check}[sys.argv[1]](sys.argv[2])
