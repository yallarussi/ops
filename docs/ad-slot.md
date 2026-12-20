# Banner slot — install, check, remove

One 300x250 banner slot per page. Banner and native only. No popunder anywhere, on any site:
it takes the tap that opens the exam file, and it puts the AdSense appeal at risk.

The key is passed on the command line, never baked into the script:

```
cdc55be282990331532c8097cbfca736
```

That key is the one that actually served: it is in the yallarussi/site history, commit `990313d`
("Mirror of live yallarussi.com (2026-12-20)"), on 3,046 pages, and commit `ca8c374` removed it.
The `48ccd67ad2223a1a03cfc9fc9bf06224` in the earlier draft of this doc is a different key that
never served. Use the `cdc55be2...` one.

## Install

```bash
python3 scripts/ad-slot.py apply <site-dir> --key cdc55be282990331532c8097cbfca736 --insert-if-missing
python3 scripts/ad-slot.py check <site-dir> --key cdc55be282990331532c8097cbfca736   # exit 1 if any page lacks it
```

`apply` fills an existing `.ad-inner` slot, and with `--insert-if-missing` adds

```html
<div class="ad-slot"><div class="ad-inner"> …two scripts… </div></div>
```

just before `</main>` on pages that have no slot at all. A rebuild that regenerates pages from
templates drops the slot; this is what puts it back without editing every template.

`check` is the regression test and belongs in the deploy lane: a page that should carry the unit
and does not makes it exit 1, and so does a page carrying two units (`atOptions` is a global, two
units break both). Wire it as the last step before a deploy, and on a schedule against the live
sitemap after.

## Pages that must never carry an ad

`--exclude` takes comma-separated path prefixes:

```bash
python3 scripts/ad-slot.py apply <site-dir> --key … --insert-if-missing --exclude app
```

- yallarussi: `app` — the 7-day drill. Nothing between the reader and the drill.
- emtehanaty: `w` — the `/w/emt-…` paper pages (891 of the 1,688 sitemap urls) are the page a
  student opens to get the exam file. No ad between the student and the exam file. That leaves
  about 797 pages that can carry one: the `/g/` grade and subject hubs, `/bac/`, `/study/`,
  `/special-needs/`, `/dates/`, `/about/`, `/contact/`, `/rights/` and the home page.

`check` takes the same flag and skips those paths, so the excluded pages are neither filled nor
counted as missing.

## Remove

```bash
python3 scripts/ad-slot.py revert <site-dir> --key cdc55be282990331532c8097cbfca736
```

That deletes the two script tags, puts the placeholder comment back, and removes the CSS line.
The page returns to its previous state.

## Tested 2026-12-20

On the full yallarussi site source (`/tmp/site-clone`, 3,110 html files):

- `apply --insert-if-missing --exclude app` → 3,109 pages filled, 0 already had it, 0 without
  `</main>`; `app/index.html` left clean.
- `check` → `pages: 3109 with the ad unit: 3109 missing: 0 more than one: 0`, exit 0.
- `revert` → 3,109 reverted, and `diff -r` against the pristine clone is empty: byte-identical.
- `check` on the reverted tree → exit 1, as it must.

## After deploying, verify on the served HTML, not the build

1. `curl -s https://<site>/ | grep -c bauval.org` → 1.
2. In a browser: `.ad-inner` holds an `<iframe>` at height >= 250 and the slot is not collapsed.
3. A 360px mobile screenshot, and look at the ad itself.
4. If the ad is gambling, casino or adult: run `revert` and redeploy. That is the one case that
   does not wait for approval.

A slot count is readiness, not income. Never report a filled slot as revenue.
