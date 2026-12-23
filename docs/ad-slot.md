# Ad slot — install, check, remove

Banner only. No popunder anywhere: it takes the tap that opens the exam file, and it puts the
AdSense appeal at risk. Native is allowed by policy but not installed yet.

The owner approved Adsterra on 2026-12-20 after seeing the numbers (190 impressions, one cent, a
fake-Chrome creative). The filters below are the condition of running it, not decoration.

## The three units

| site | unit | format | key | width x height |
|---|---|---|---|---|
| yallarussi.com | 32965325 | Banner 300x250 | `cdc55be282990331532c8097cbfca736` | 300 x 250 |
| emtehanaty.com | 32967389 | Banner 300x250 | `48ccd67ad2223a1a03cfc9fc9bf06224` | 300 x 250 |
| mintkash.com | 32988035 | Banner 320x50 | `00b0e1202d45dc9b8a2254b54bf39123` | 320 x 50 |

The mintkash unit is registered on `mintkash.com` (site 6298493, added 2026-12-20) because the
older unit 32970132 is registered on `app.mintkash.com` and its numbers land under the wrong site.

Keys and sizes come from GET CODE in the Adsterra panel, not from memory. The sizes matter: the
snippet carries them, and a 320x50 unit written as 300x250 renders wrong or not at all.

Popunder units exist on the account and are `Active` (yallarussi 32965324, emtehanaty 32967382,
mintkash none). They cannot be paused from the panel, and that is fine: a unit only serves where
its code is installed, and we install only the banner keys above.

## Install

```bash
python3 scripts/ad-slot.py apply <site-dir> --key <key> --width 300 --height 250 --insert-if-missing [--exclude app]
python3 scripts/ad-slot.py check <site-dir> --key <key> [--exclude app]     # exit 1 = fail the deploy
python3 scripts/ad-slot.py revert <site-dir> --key <key>
```

`apply` fills an existing `.ad-inner` slot, and with `--insert-if-missing` adds

```html
<div class="ad-slot"><div class="ad-inner"> …two scripts… </div></div>
```

just before `</main>` on pages that have no slot. A rebuild that regenerates pages from templates
drops the slot; this puts it back without editing every template.

`check` is the regression test and belongs in the deploy lane as the last step: a page that should
carry the unit and does not makes it exit 1, and so does a page carrying two units (`atOptions` is
a global, two units break both). `--exclude` takes comma-separated path prefixes that must never
carry an ad, and `check` skips the same paths.

Tested 2026-12-20 on the full yallarussi source (3,110 html files): `apply --insert-if-missing
--exclude app` filled 3,109 pages and left `app/index.html` clean; `check` reported 0 missing and
0 duplicated; `revert` then `diff -r` against the pristine clone was empty — byte-identical. The
320x50 variant was tested the same way and wrote `'height' : 50, 'width' : 320`.

## The slot that exists but never shows

yallarussi.com shipped `.ad-slot { display: none; }` and `.ad-slot.is-filled { display: block; }`,
with nothing in the page adding `is-filled`. The ad script ran, the iframe was created at the right
300x250, and the whole slot stayed `display:none` - so the site with the most pages earned nothing
from a slot that looked installed. Diagnosed 2026-12-21 18:51 EET: `.ad-slot` computed display
`none`, iframe 0x0.

`apply` now adds one line to the site CSS when it finds that pattern:

```css
.ad-slot:has(.ad-inner iframe) { display: block; }
```

With that line the slot measured 316x295 and the iframe 300x250 on the live page, and the creative
rendered. No JavaScript, no `is-filled`, nothing to break on the next rebuild.

**Check for this on every site**: a slot is only working when the iframe has a non-zero size on the
served page, not when the script tag is present.

## Placement

- **emtehanaty `/w/…` paper pages: below the download, never above it.** Those 891 pages are the
  only pages with real traffic, so they are not excluded — but a student landing there wants the
  paper, and an ad above the download is a tax on a student. The slot goes at the end of `</main>`,
  after the download link. Nothing above it.
- **yallarussi `/app/` (the 7-day drill): no ad at all.** `--exclude app`.
- One unit per page. Never two.

## What the Adsterra panel does and does not give

Checked 2026-12-20 in the live publisher panel (beta.publishers.adsterra.com):

- **Adult ads: off, and locked off** (the switch is disabled). That is the only creative control in
  the panel.
- **No category blacklist and no advertiser blacklist.** Checked again 2026-12-20 with direct
  routes: `/websites/6295200`, `/websites/6295200/settings`, `/blocklist`, `/settings/blocklist` all
  return 404, the help center has zero articles for "blacklist", and their malvertising article
  says to contact support with the time and device. Blocking a category (gambling, for example) is
  a support request, not a setting. There is no such control anywhere in the
  panel: not in Settings (account, password, API, notifications, sessions), not per website, not in
  the ad unit dialog. The unit dialog offers a name, a format, a size and the adult switch.
- **No pause.** A unit's row menu has only About and Copy ID; status stays Active.
- **ads.txt: Adsterra says it does not provide one** — "we do not provide ads.txt files, as our
  advertisers do not require them" (help-publishers.adsterra.com, searched 2026-12-20). So a
  404 ads.txt is not an Adsterra problem. It is an AdSense problem: the line to add when the
  appeal lands is `google.com, <pub-id>, DIRECT, f08c47fec0942fa0`.

Because the panel cannot block categories, the block has to be requested from Adsterra support in
writing, and the real defence is the render review below.

## Render review every two days

A deceptive creative that gets past their scan is our problem. Every two days, load a page per
site in a browser and look at the ad itself:

- fake browser update / "your device needs updating", fake virus or security warning, fake
  software download, fake prize or "you won"
- gambling, casino, adult

If one appears: screenshot it, note the site and time, and report it. Do not pull the network; the
owner was explicit. Block the advertiser through Adsterra support with the screenshot.

## Privacy

A page that carries a network and does not name it is the lie this work exists to remove. The
sentence, verbatim on every site that carries ads, with its own link:

> بنستخدم Adsterra لعرض إعلانات. Adsterra ممكن تستخدم كوكيز لقياس الإعلانات. سياسة الخصوصية بتاعتهم: https://adsterra.com/privacy-policy/

emtehanaty has `/rights/`, not `/privacy`, and gets the same sentence in the same words.

## After deploying, verify on the served HTML, not the build

1. `curl -s https://<site>/ | grep -c bauval.org` → 1.
2. In a browser: `.ad-inner` holds an `<iframe>` at the unit's height and the slot is not collapsed.
3. A 360px mobile screenshot, and look at the ad itself.
4. If the creative is deceptive, gambling or adult: screenshot, report, block the advertiser.

## Verifying the render, honestly

`https://bauval.org/22/<key>` returns an empty 0-byte body when the request has no browser
User-Agent, and 61,908 bytes with a real UA and Referer. A headless or datacenter browser can
therefore show the slot with no iframe inside it while real visitors see the ad. So:

- curl with `-H 'User-Agent: Mozilla/5.0 …' -H 'Referer: https://<site>/'` proves the unit is
  eligible and serving the loader.
- A render claim needs a real-device screenshot of the slot, not a headless browser.

A slot count is readiness, not income. Never report a filled slot as revenue.

## What Adsterra support has told us in writing

Recorded so nobody asks again. Ticket #171185606, the publisher panel's Intercom thread.

- **ads.txt:** "We do not provide an ads.txt file as our advertisers do not require it." They
  offered the account data so we can publish our own. So `deploy/ads-txt/` stays our job, and a
  missing vendor ads.txt is not a defect to chase.
- **Category blocking:** on 2026-12-21 Paul unlinked "Gambling/Betting/Casino and Alert campaigns"
  from the account. That is the one block they have actually done for us, and it is account-wide.
- **Screenshots:** they do not open links. A screenshot sent as a URL is a screenshot that never
  arrived ("unfortunately, your screenshots were not attached"). Send the file itself in the chat.
- **The unlink did not hold:** the fake Android security-update creative served again on
  mintkash.com on 2026-12-23, after the unlink. Every recurrence needs its own screenshot, its own
  message, and a request for the advertiser's name in writing.
- **Composer:** the panel's message box sends on Enter, so a message with blank lines arrives as
  several separate bubbles. Type one paragraph, then press the send arrow.
