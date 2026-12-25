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
