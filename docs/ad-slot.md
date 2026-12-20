# Ad slot — the mechanism, and why it is empty

**No network is approved. The slots stay empty.** This doc records the tool, the placement rules
and the reason the first network was pulled, so the next person does not repeat it.

## Why Adsterra is out (2026-12-20)

The sprint pulled it at 15:28, not for policy, for the creative: **Adsterra served a fake-Chrome
ad** ("your browser needs updating") to hospitality workers who came to learn a language. At
0.06–0.13 per thousand that earned **one cent across 190 impressions**. One cent is not worth
showing a person a lie.

So the rule for the next network: **it must vet creative before it reaches a page, and it must
have a written creative policy we can read.** AdSense, if the appeal lands, is that network.
If it does not, find one with a written policy and show the policy before any code ships.

The unit that served (`cdc55be282990331532c8097cbfca736`, yallarussi/site commit `990313d`,
removed in `ca8c374`) is recorded here only so nobody "rediscovers" it and thinks it is new.
**Do not deploy it.**

## What is still worth keeping

The tool, the check and the full-corpus test. That half is done and it is the half that stops the
next rebuild from silently losing a slot.

```bash
python3 scripts/ad-slot.py apply  <site-dir> --key <key> --insert-if-missing [--exclude app]
python3 scripts/ad-slot.py check  <site-dir> --key <key> [--exclude app]   # exit 1 = fail the deploy
python3 scripts/ad-slot.py revert <site-dir> --key <key>
```

`apply` fills an existing `.ad-inner` slot, and with `--insert-if-missing` adds

```html
<div class="ad-slot"><div class="ad-inner"> …two scripts… </div></div>
```

just before `</main>` on pages that have no slot at all. A rebuild that regenerates pages from
templates drops the slot; this puts it back without editing every template.

`check` is the regression test and belongs in the deploy lane as the last step: a page that should
carry the unit and does not makes it exit 1, and so does a page carrying two units (`atOptions` is
a global, two units break both). `--exclude` takes comma-separated path prefixes that must never
carry an ad, and `check` skips the same paths.

Tested 2026-12-20 on the full yallarussi source (3,110 html files): `apply --insert-if-missing
--exclude app` filled 3,109 pages and left `app/index.html` clean; `check` reported 0 missing and
0 duplicated; `revert` then `diff -r` against the pristine clone was empty — byte-identical.

## Placement rules

- **emtehanaty `/w/…` paper pages: below the download, never above it.** Those 891 pages are the
  only pages with real traffic, so they are not excluded — but a student landing there wants the
  paper, and an ad above the download is a tax on a student. Below it, they scroll past it on the
  way to the next thing or they do not see it at all. Both are fine. Above is not.
- **yallarussi `/app/` (the 7-day drill): no ad at all.** Nothing between the reader and the drill.
  `--exclude app`.
- One unit per page. Never two.

## Privacy

A page that carries a network and does not name it is the lie this work exists to remove. The
sentence, used verbatim on every site that carries a network, with its own link:

> بنستخدم Adsterra لعرض إعلانات. Adsterra ممكن تستخدم كوكيز لقياس الإعلانات. سياسة الخصوصية بتاعتهم: https://adsterra.com/privacy-policy/

Swap the network name and link when the network changes; keep the shape. emtehanaty has `/rights/`,
not `/privacy`, and gets the same sentence in the same words.

## After deploying, verify on the served HTML, not the build

1. `curl -s https://<site>/ | grep -c bauval.org` → 1.
2. In a browser: `.ad-inner` holds an `<iframe>` at height >= 250 and the slot is not collapsed.
3. A 360px mobile screenshot, and look at the ad itself.
4. If the ad is gambling, casino, adult or a fake-software update: run `revert` and redeploy. That
   is the one case that does not wait for approval.

A slot count is readiness, not income. Never report a filled slot as revenue.
