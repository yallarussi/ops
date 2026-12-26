# Every check samples every page family

The rule, from the night of 2026-12-20: **927 pages served no CSS and no audio player for a day
and nobody saw it, because every check opened the home page or an Arabic inner page.** The tool
was not the blind spot. The sample was.

So: a check that says "the site is fine" must open at least one page from each family of paths the
site actually has, and must fetch what that page points at (its stylesheet, its player script), not
just the page itself. A 200 on the HTML proves almost nothing if the CSS behind it is a 404.

## How `scripts/site-health.py` does it

For each site it reads `sitemap.xml`, groups the URLs by their first path segment, and probes one
page per family:

- the page answers 200, is more than 500 bytes, and has a closing `</html>` (a truncated page fails)
- the page links at least one stylesheet (a page that links none fails)
- every stylesheet it links answers 200, is more than 500 bytes, and is not served as `text/html`

When a site has more families than the cap (40), the sample is spread evenly across the sorted
family list instead of taking the first 40 alphabetically, and the root is always included. Small
sites get full coverage: emtehanaty 12/12 families, mintkash 4/4, yallarussi 40 of 258.

```bash
python3 scripts/site-health.py             # all three sites, exit 1 if anything fails
python3 scripts/site-health.py --json
python3 scripts/site-health.py --no-families   # skip the family sample
```

Tested 2026-12-20: live run over the three sites in 4.9s, 40/258 + 12/12 + 4/4 families, 153 assets,
no failures. Against a fixture with a stylesheet that 404s it reports
`-> http://…/style.css answered 404`, so the detector fails a page that serves unstyled, which is
the case it exists for.

## One command: `scripts/preflight.py`

HTTP only, no browser, no login. Runs the checks that have each failed once, on all three sites,
and exits 1 so a deploy lane can gate on it:

```bash
python3 scripts/preflight.py            # all three
python3 scripts/preflight.py --json     # for a workflow
```

Per site: ads.txt answers 200, the home page carries exactly one ad unit with the expected key and
size, the Web Analytics beacon is present, `.ad-slot` is not hidden by CSS with no rule to show it,
and one page per path family answers 200, carries the beacon and loads its stylesheet.

Tested 2026-12-21: all three sites pass in 12s. The slot-visibility rule fails on the CSS that was
live on yallarussi before the fix and passes after it, so the check catches the failure it exists
for instead of always saying OK.

## The other checks in this repo

- `scripts/site-check.py` — yallarussi data freshness (version, row counts, edge `age`/`etag`).
- `scripts/ad-slot.py check` — every page that should carry an ad unit carries exactly one.
- `scripts/competitors.py` — the competitor snapshot.

Each of them fails the deploy, not just prints a line. A check that only prints is a check nobody
reads.

## When the beacon fires and the numbers still say nothing (open, 2026-12-25)

On 23 and 24 December Cloudflare Web Analytics recorded **no rows at all** for emtehanaty.com and
yallarussi.com, while the same dataset recorded 7 visits for mintkash.com on the 23rd and 1 on the
24th. The seven-day picture by site, from `rumPageloadEventsAdaptiveGroups`:

| day | emtehanaty | yallarussi | mintkash |
|---|---|---|---|
| 2026-12-19 | 12 | 20 | 93 |
| 2026-12-20 | 9 | 57 | 87 |
| 2026-12-21 | 66 | 28 | — |
| 2026-12-22 | 7 | 2 | — |
| 2026-12-23 | — | — | 7 |
| 2026-12-24 | — | — | 1 |

**What is ruled out.** The beacon is not missing and the guard is not the cause. A clean browser
profile with no `emt_ops`/`yr_ops` cookie loads emtehanaty.com and makes both requests —
`static.cloudflareinsights.com/beacon.min.js` and `cloudflareinsights.com/cdn-cgi/rum` — so a
normal visitor's browser does send the pageview. With the ops cookie present, neither request is
made, which is the behaviour the guard was written for. `beacon-check.py` passes on all eight
pages, and `beacon-audit.py` finds the tag on every sampled page of all three sitemaps.

**So the loss is between the browser and the dataset, not on the page.** The next thing to check is
the Web Analytics site in the Cloudflare dashboard (is the site still enabled, is it receiving, what
does its own live view show), then whether the rows are landing under a different site tag: a
fourth tag, `2b7b4ee9bc664f3095af41acda56b2bf`, recorded exactly 1 visit a day on 22, 23 and 24
December, and nobody here knows which site that is.

Until this is closed, a day with no rows is written as **"no rows recorded"**, never as zero
visitors. Those are different claims.

## Root cause, found 2026-12-25: the snippet carried the site tag where the site token belongs

The account API returns two different 32-hex strings per Web Analytics site, and the dashboard
shows the tag far more prominently:

| site | site_tag (what our pages sent) | site_token (what the beacon needs) |
|---|---|---|
| emtehanaty.com | `683b8ec3cae1435eb88e68a5fa929f69` | `4e5d6c39f459497b80632b430cef2449` |
| yallarussi.com | `aba3574b4bc94c82934bc36409c963b1` | `1f87ada4d92d4800aeaab8cc83a2dbcc` |
| mintkash.com | `cc17feb7e5a2454683400b998316a971` | `93c859c2aba34ed998734e6318da3495` |

The API's own `snippet` field for each site uses the **site_token**. Our pages used the tag.

**The control that settles it:** the fourth site on the account, `quickkit-a0d.pages.dev`
(site_tag `2b7b4ee9bc664f3095af41acda56b2bf`), serves `"token": "47cf2a9bbcf84e36a12e67c70ac3d978"`
— its site token — and it is the only site on the account that recorded rows on 22, 23 and 24
December. Every site that sent the tag recorded nothing once the edge injection stopped.

**So the sequence was:** until 22 December the zone injected the beacon itself with the right
token, and the page-level snippet was irrelevant. On 23 December the sites moved to the JS snippet,
the page became the only source, and the page was carrying the wrong string. The beacon loaded,
fired, and Cloudflare dropped every request.

**The fix** is one string per site: replace the tag with the site token in the guarded loader.
`beacon-check.py` now expects the site token and prints both values when they differ, so it stays
red until the sites are corrected — on purpose, because this is a total loss of visitor data, not a
cosmetic gap.

## The check searched for a word and found the wrong word (2026-12-25)

Basel asked for pages whose title promises something the page does not hold. The first pass walked
100 pages from the Search Console export and compared each title with the page, searching the page
text for the word the title promised. It reported 8 pages. Five of them were fine.

The five grade pages (`/g/g3p/`, `/g/g1p/`, `/g/g5p/`, `/g/g6p/`, `/g/g2p/`) carry a section called
«نماذج امتحان مدرسة» with 1 to 10 real papers. The check searched for **«نموذج»** — singular. Those
pages say **«نماذج»** — plural. The material was there, the search missed it, and the page was
reported as empty. It is the same bug as searching for «ورقة» and hitting «مواصفات الورقة».

The same pass made the opposite error about `/dates/`: its title promises «كل صف ومحافظة», and the
page holds all 27 governorates with a source on every date. Nothing was wrong with it. Rewriting that
title because its CTR is 0.8% would have thrown away a working page and called it a fix.

**The rule: define the thing you are counting, then count it.** `scripts/title-truth.py` counts
structures the site publishes — the numbers in the page's own count line (`<p class="h2sub">`) and
the `<li class="file">` items inside `<section id="school-exams">` — instead of searching for the
promise word. Its `--self-test` holds the three cases that matter: a healthy page must pass, a
specs-only page must fail, and the plural trap (4 school papers behind a count line that says
«٢٢ ملف») must pass. **A gate that fails a healthy page teaches people to ignore it, and then it
protects nothing.**

## A check that costs more than the thing it measures (2026-12-26)

On 25 December emtehanaty.com took **226,381 requests**. **210,580 of them were our own tools.**
Two of them, `emtehanaty-audit` and `emtehanaty-gate`, walked the live domain 123,848 and 83,020
times, and `title-truth` added 2,090 re-reading pages that had not changed. The day's
`human_strict` estimate was **14**, and Web Analytics recorded **23 visits of which 20 were flagged
bot** - **3 visitors**.

The numbers were not wrong. They were buried: 99.7% of the day's requests were us, so every
percentage, every "top page" and every human estimate was computed over our own noise. A check that
opens the live site on a schedule to re-read content that lives in a build directory is not
measuring the site; it is changing what the site's numbers say.

**After the deploy lane stopped its two tools and `title-truth` moved to `--build`: 2,060 requests
and 277 human visits in the same day.** Same site, same audience, 110x fewer requests.

**The rule:** content checks run on the build, before publish (`--build /tmp/emt-preview`). The live
domain is for what only the live domain can answer - a beacon that has to execute, a redirect, a
canonical - and then on a sample, once. `beacon-audit` stays live on purpose: a beacon either loads
in a browser or it does not, and a file on disk cannot say.

**And order by size, not by existence.** 222 requests a day from `og-titles` and `beacon-audit`
against 2,060 total is not a problem worth a rewrite; 207,000 is. A fix that saves 222 is not a fix,
and a check that costs 207,000 is not a check.
