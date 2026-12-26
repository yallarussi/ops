#!/usr/bin/env python3
"""A title that promises what the page does not have.

On 2026-12-25 three emtehanaty pages said "امتحانات دمج — الأول الثانوي" in the title while the page
held 15 paper *specifications* and not one exam paper. A student who searched for the exams lands on
specs. They are the pages this script fails.

The first pass at finding them searched the page text for the word «نموذج» and flagged five more
pages that were fine: those carry «نماذج امتحان مدرسة» (plural) and the search looked for the
singular. Searching for a word catches the wrong word - «ورقة» against «مواصفات الورقة» is the same
bug. So nothing here is decided by searching page text for a promise word. The evidence side counts
structures the site itself publishes:

    models = «نموذج استرشادي» in the page's own count line
           + <li class="file"> inside <section id="school-exams">
           + «ورقة امتحان» in the page's own count line

  FAIL  the title says نماذج/نموذج and models == 0
  FAIL  the title says امتحانات (not امتحاناتي) on a /g/ or /special-needs/ page and models == 0
  WARN  models > 0 and the title does not say نماذج (may be a deliberate choice, so not a failure)

Pages with no count line are skipped: they are not grade pages, and guessing at their content is how
the first pass went wrong.

    python3 scripts/title-truth.py --build /tmp/emt-preview --gate      # the build, before publish
    python3 scripts/title-truth.py emtehanaty.com --limit 30 --gate     # a live sample, after publish
    python3 scripts/title-truth.py --self-test

Run it on the build, not on the live site. On 2026-12-25 our own tools made 207,000 requests to
emtehanaty.com in one day (emtehanaty-audit 123,848 and emtehanaty-gate 83,020) walking the live
domain instead of the files, and buried the day's human numbers under them. The live domain gets a
sample, once, after publish - not an enumeration every six hours.

Exit 0 unless --gate is given, then exit 1 when any page fails.
"""
import argparse
import concurrent.futures as cf
import html
import json
import os
import re
import sys
import urllib.error
import urllib.request

UA = 'InstinctBot/1.0 (+https://yallarussi.com/bot) title-truth'
SITEMAP_CANDIDATES = ('/sitemap.xml', '/sitemap_index.xml')
LOC = re.compile(r'<loc>\s*([^<\s]+)\s*</loc>', re.I)
TITLE = re.compile(r'<title[^>]*>(.*?)</title>', re.I | re.S)
H2SUB = re.compile(r'<p class="h2sub">(.*?)</p>', re.I | re.S)
SCHOOL_SEC = re.compile(r'<section id="school-exams".*?</section>', re.I | re.S)
FILE_ITEM = re.compile(r'<li class="file"', re.I)
TAG = re.compile(r'<[^>]+>')
DIGITS = {ord(a): str(i) for i, a in enumerate('٠١٢٣٤٥٦٧٨٩')}
DIGITS.update({ord(a): str(i) for i, a in enumerate('۰۱۲۳۴۵۶۷۸۹')})
# The title side is a word match on purpose: the claim under test is the words themselves.
MODELS_IN_TITLE = re.compile('نماذج|نموذج')
# A subject label the site itself carries wrong: «الإصطناعي» is hamzat qat where the word takes
# hamzat wasl. A title is indexed as written, so it is corrected here and reported, and the label
# the page is built from needs the same fix or the generator keeps putting it back.
SPELLING = {'الإصطناعي': 'الاصطناعي'}
YEAR_PAIR = re.compile(r'(20\d\d)\s*/\s*(20\d\d)')
AR_DIGITS = '٠١٢٣٤٥٦٧٨٩'
EXAMS_IN_TITLE = re.compile('امتحانات(?!ي)')
# The evidence side is counted, never searched.
# A count is a number followed by the word for the thing. Matching the word alone is what let
# «نماذج امتحان مدرسة» pass for a model count on 2026-12-25; a number has to be attached to it.
UNITS = (
    ('papers', re.compile(r'ورقات?$')),
    ('models', re.compile(r'نماذج?$|نموذج$')),
    ('specs', re.compile(r'مواصفات?$|مواصفة$')),
    ('books', re.compile(r'كتب$|كتاب$')),
    ('assessments', re.compile(r'تقييم$|تقييمات$')),
)
COUNT_PAIR = re.compile(r'(\d+)\s+([\u0600-\u06FF]+)')


def get(url, timeout=25):
    req = urllib.request.Request(url, headers={'User-Agent': UA})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, r.read().decode('utf-8', 'replace')
    except urllib.error.HTTPError as e:
        return e.code, ''
    except Exception:
        return 0, ''


def build_urls(build, prefixes):
    """Every page in a build directory, as file:// style URLs the same rules can read."""
    out = []
    for root, _dirs, files in os.walk(build):
        if 'index.html' in files:
            path = '/' + os.path.relpath(root, build).replace(os.sep, '/').strip('/') + '/'
            path = path.replace('/./', '/')
            if path == '/./':
                path = '/'
            if prefixes and not path.startswith(prefixes):
                continue
            out.append((path, os.path.join(root, 'index.html')))
    return sorted(out)


def sitemap_urls(site):
    for cand in SITEMAP_CANDIDATES:
        st, body = get('https://' + site + cand)
        if st != 200 or not body:
            continue
        urls = LOC.findall(body)
        if any(u.endswith('.xml') for u in urls):
            out = []
            for sub in urls:
                st2, b2 = get(sub)
                if st2 == 200 and b2:
                    out.extend(LOC.findall(b2))
            if out:
                return out, 'https://' + site + cand
        if urls:
            return urls, 'https://' + site + cand
    return [], None


def counts(body):
    """What the page says it holds, in its own count line plus the school-exams section."""
    m = H2SUB.search(body)
    if not m:
        return None
    line = html.unescape(TAG.sub(' ', m.group(1))).translate(DIGITS)
    line = re.sub(r'\s+', ' ', line)
    out = {name: 0 for name, _ in UNITS}
    for num, word in COUNT_PAIR.findall(line):
        for name, unit in UNITS:
            if unit.search(word):
                out[name] += int(num)
                break
    sec = SCHOOL_SEC.search(body)
    out['school'] = len(FILE_ITEM.findall(sec.group(0))) if sec else 0
    out['evidence'] = out['papers'] + out['models'] + out['school']
    out['line'] = line
    return out


def judge(url, body):
    t = TITLE.search(body)
    title = html.unescape(t.group(1).strip()) if t else ''
    return {'url': url, 'title': title, 'counts': counts(body)}


def findings(rec):
    """Return (level, code, detail) tuples for one page."""
    c, title = rec['counts'], rec['title']
    if c is None:
        return [('skip', 'no-count-line', '')]
    out = []
    path = re.sub(r'^https?://[^/]+', '', rec['url'])
    if MODELS_IN_TITLE.search(title) and c['evidence'] == 0:
        out.append(('FAIL', 'title-promises-models',
                    f"models={c['evidence']} (papers={c['papers']} models={c['models']} school={c['school']})"))
    # A page that holds specifications *about* the exam, and no exam, is titled "امتحانات".
    # That is the 2026-12-25 special-needs case. A subject page holding one ministry book and no
    # paper has the same shape editorially, so the line is drawn where the parent drew it: specs and
    # nothing else. A title that already says مواصفات is honest and is excluded.
    specs_only = (c['specs'] > 0 and c['evidence'] == 0 and c['assessments'] == 0
                  and c['books'] == 0 and 'مواصفات' not in title)
    if path.startswith(('/g/', '/special-needs/')) and EXAMS_IN_TITLE.search(title) and specs_only:
        out.append(('FAIL', 'title-promises-exams',
                    f"specs only: specs={c['specs']} papers={c['papers']} models={c['models']} school={c['school']}"))
    if c['evidence'] > 0 and not MODELS_IN_TITLE.search(title):
        out.append(('WARN', 'page-has-models-title-does-not',
                    f"models={c['evidence']}"))
    return out


def suggest(rec):
    """The title this page's own data supports: its noun, its year, spelled right."""
    c, title = rec['counts'], rec['title']
    if c is None:
        return title
    new = title
    if c['evidence'] == 0:
        # drop a model promise from a list like «النماذج والمواعيد والتقييمات»
        for frag in ('النماذج و', 'والنماذج و', 'نماذج و', ' النماذج', 'نماذج'):
            if frag in new:
                new = new.replace(frag, '', 1)
                break
        new = re.sub(r'—\s*—', '—', new)
        new = re.sub(r'—\s*و', '— ', new)
        new = re.sub(r'\s{2,}', ' ', new).strip()
        if new == title and EXAMS_IN_TITLE.search(title) and c['specs'] > 0:
            # «امتحانات دمج — الأول الثانوي» holding specifications only
            new = EXAMS_IN_TITLE.sub('مواصفات امتحانات', title, count=1)
    for wrong, right in SPELLING.items():
        new = new.replace(wrong, right)
    # every other title on the site carries the academic year; take it from the page's count line
    m = YEAR_PAIR.search(c['line'])
    if m and '٢٠٢٧' not in new and '2027' not in new:
        year = ''.join(AR_DIGITS[int(d)] for d in m.group(2))
        head, sep, brand = new.partition(' | ')
        new = (head + ' ' + year + (sep + brand if sep else '')).strip()
    return new


def self_test():
    """Two-way control: the gate must pass a healthy page and fail the broken one."""
    ok = True
    healthy = ('<title>امتحانات الثاني الإعدادي ٢٠٢٧ — النماذج والمواعيد والتقييمات | امتحاناتي</title>'
               '<p class="h2sub">٣٠ ملف</p>'
               '<section id="school-exams"><ul class="files">' + '<li class="file">x</li>' * 10 + '</ul></section>')
    broken = ('<title>امتحانات دمج — الأول الثانوي | امتحاناتي</title>'
              '<p class="h2sub">15 مواصفة · 2026/2027</p>')
    plural = ('<title>امتحانات الثالث الإعدادي ٢٠٢٧ — النماذج والمواعيد والتقييمات | امتحاناتي</title>'
              '<p class="h2sub">٢٢ ملف</p>'
              '<section id="school-exams"><ul class="files">' + '<li class="file">x</li>' * 4 + '</ul></section>')
    # the generator has to add the year the page's count line carries, and fix the spelling the
    # site's own label gets wrong, or the reviewed text and the generated text drift apart
    want = 'مواصفات امتحانات دمج — الأول الثانوي ٢٠٢٧ | امتحاناتي'
    got = suggest(judge('https://emtehanaty.com/special-needs/integration/g1s/',
                        '<title>امتحانات دمج — الأول الثانوي | امتحاناتي</title>'
                        '<p class="h2sub">15 مواصفة · 2026/2027</p>'))
    if got != want:
        ok = False
        print(f'  self-test WRONG generated title: {got!r} want {want!r}')
    else:
        print('  self-test ok    generator adds the year: ' + got)
    got2 = suggest(judge('https://emtehanaty.com/g/g1s/weekly-programming-ai-arabic/',
                         '<title>امتحانات الأول الثانوي البرمجة والذكاء الإصطناعي ٢٠٢٧ | امتحاناتي</title>'
                         '<p class="h2sub">١ مواصفة · 2026/2027</p>'))
    if 'الإصطناعي' in got2 or 'الاصطناعي' not in got2:
        ok = False
        print(f'  self-test WRONG spelling: {got2!r}')
    else:
        print('  self-test ok    generator fixes the spelling: ' + got2)
    cases = [('healthy page (10 school papers)', healthy, 'https://emtehanaty.com/g/g2p/', False),
             ('broken page (specs only, title says exams)', broken, 'https://emtehanaty.com/special-needs/integration/g1s/', True),
             ('plural trap (4 school papers, count line says «٢٢ ملف»)', plural, 'https://emtehanaty.com/g/g3p/', False)]
    for name, body, url, want_fail in cases:
        got = any(f[0] == 'FAIL' for f in findings(judge(url, body)))
        state = 'ok' if got == want_fail else 'WRONG'
        if got != want_fail:
            ok = False
        print(f'  self-test {state:5s} {name}: fail={got} want={want_fail}')
    return 0 if ok else 1


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('site', nargs='?')
    ap.add_argument('--build', help='a built site directory to check on disk instead of a live site')
    ap.add_argument('--limit', type=int, default=0, help='0 = every page in the sitemap')
    ap.add_argument('--paths', default='/g/,/special-needs/', help='comma-separated path prefixes; empty = all')
    ap.add_argument('--workers', type=int, default=8)
    ap.add_argument('--generate', action='store_true', help='print the title each page data supports')
    ap.add_argument('--json', action='store_true')
    ap.add_argument('--gate', action='store_true')
    ap.add_argument('--verbose', action='store_true', help='list every WARN row, not just the count')
    ap.add_argument('--self-test', action='store_true')
    a = ap.parse_args()
    if a.self_test:
        return self_test()
    if not a.site and not a.build:
        ap.error('a site or --build is required unless --self-test')

    if a.build:
        pages = build_urls(a.build, tuple(p.strip() for p in a.paths.split(',') if p.strip()))
        print(f'build {a.build}: {len(pages)} pages on disk (no HTTP at all)')
        fails = warns = skipped = 0
        rows = []
        for path, f in pages:
            url = 'https://build.invalid' + path
            rec = judge(url, open(f, encoding='utf-8', errors='replace').read())
            fs = findings(rec)
            if any(x[0] == 'skip' for x in fs):
                skipped += 1
                continue
            for level, code, detail in fs:
                if level == 'FAIL':
                    fails += 1
                elif level == 'WARN':
                    warns += 1
                rows.append({'level': level, 'code': code, 'url': path, 'title': rec['title'],
                             'detail': detail, 'suggested': suggest(rec) if level == 'FAIL' else ''})
        shown = [r for r in rows if r['level'] == 'FAIL' or a.verbose]
        for r in sorted(shown, key=lambda x: (x['level'] != 'FAIL', x['url'])):
            print(f"  {r['level']:4s} {r['code']:28s} {r['url']}")
            print(f"        title: {r['title'][:90]}")
            print(f"        {r['detail']}")
            if a.generate and r['suggested'] and r['suggested'] != r['title']:
                print(f"        would be: {r['suggested'][:100]}")
        print(f'  FAIL {fails} · WARN {warns} · skipped (no count line) {skipped}')
        if a.json:
            print(json.dumps({'build': a.build, 'checked': len(pages), 'fails': fails,
                              'warns': warns, 'rows': rows}, ensure_ascii=False, indent=1))
        return 1 if (a.gate and fails) else 0

    urls, src = sitemap_urls(a.site)
    if not urls:
        print(f'no sitemap found for {a.site}', file=sys.stderr)
        return 2
    prefixes = tuple(p.strip() for p in a.paths.split(',') if p.strip())
    if prefixes:
        urls = [u for u in urls if re.sub(r'^https?://[^/]+', '', u).startswith(prefixes)]
    if a.limit:
        urls = urls[:a.limit]

    recs = []
    with cf.ThreadPoolExecutor(max_workers=a.workers) as ex:
        for rec in ex.map(lambda u: judge(u, get(u)[1]), urls):
            recs.append(rec)

    print(f'{a.site}: {len(recs)} pages from {src}, paths {",".join(prefixes) or "all"}')
    print('  evidence = papers + ministry models + school-exam papers (counted, not searched)')
    fails = warns = skipped = 0
    rows = []
    for rec in recs:
        fs = findings(rec)
        if any(f[0] == 'skip' for f in fs):
            skipped += 1
            continue
        for level, code, detail in fs:
            if level == 'FAIL':
                fails += 1
            elif level == 'WARN':
                warns += 1
            rows.append({'level': level, 'code': code, 'url': rec['url'], 'title': rec['title'],
                         'detail': detail, 'suggested': suggest(rec) if level == 'FAIL' else ''})
    shown = [r for r in rows if r['level'] == 'FAIL' or a.verbose]
    for r in sorted(shown, key=lambda x: (x['level'] != 'FAIL', x['url'])):
        print(f"  {r['level']:4s} {r['code']:28s} {r['url']}")
        print(f"        title: {r['title'][:90]}")
        print(f"        {r['detail']}")
        if a.generate and r['suggested'] and r['suggested'] != r['title']:
            print(f"        would be: {r['suggested'][:100]}")
    print(f'  FAIL {fails} · WARN {warns} · skipped (no count line) {skipped}')
    if a.json:
        print(json.dumps({'site': a.site, 'source': src, 'checked': len(recs), 'fails': fails,
                          'warns': warns, 'rows': rows}, ensure_ascii=False, indent=1))
    if a.gate and fails:
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
