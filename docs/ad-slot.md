# Ad slot on emtehanaty — install and removal

The slot already exists on every page: `<div class="ad-inner">` with an `ADSTERRA-SLOT` comment,
inside a `.ad-slot` that `assets/style.css` keeps `display:none` until a `<script>` sits inside
`.ad-inner`. So filling it shows the slot, and removing the scripts hides it again.

## Install (before a deploy)

```bash
python3 scripts/ad-slot.py apply <site-dir>
python3 scripts/ad-slot.py check <site-dir>     # every page should show "with ad loader"
```

`apply` replaces the comment inside `.ad-inner` on every `.html` page with the two Adsterra
script tags, and adds one CSS line after the existing `.ad-inner` rule:

```css
.ad-inner:not(:has(iframe)) { background: #f7f7f7; border: 1px solid #ececec; border-radius: 8px; }
```

One unit per page only: `atOptions` is a global and two units break both.
The popunder unit `32967382` is deliberately not installed — a popunder takes the tap that opens the exam file.

## Remove (the revert)

```bash
python3 scripts/ad-slot.py revert <site-dir>
```

That deletes the two script tags inside `.ad-inner`, puts the placeholder comment back, and removes
the CSS line. Removing the scripts alone is enough to hide the slot, because `.ad-slot` is
`display:none` unless `.ad-inner` contains a `<script>`.

The exact one-line revert, if you are editing by hand: in every page, delete the two `<script>`
tags inside `<div class="ad-inner">` — the `atOptions` one and the
`bauval.org/22/48ccd67ad2223a1a03cfc9fc9bf06224` one. The page returns to its previous state.

Tested 2026-12-20 on 5 live pages (home, grade hub, subject page, /dates/, a paper page):
`apply` filled 5/5 and added the CSS line; `apply` then `revert` returned all 5 pages and the
stylesheet byte-identical to the originals.

## After deploying, verify on the served HTML, not the build

1. `curl -s https://emtehanaty.com/ | grep -c bauval.org` → 1 (the loader is in the served HTML).
2. In a browser: `.ad-inner` contains an `<iframe>` with height >= 250 and the slot is not collapsed.
3. A 360px mobile screenshot, and look at the ad itself.
4. If the ad is gambling, casino or adult: run `revert` and redeploy. That is the one case that
   does not wait for approval — a casino banner on a school exam site is not a revenue question.
