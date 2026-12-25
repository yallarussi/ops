# The properties we run, and the identifiers that measure them

Written 2026-12-25 after a site on the account turned out to be ours and unrecorded. A live property
nobody has written down is the same defect as an empty exemption list: it exists, it produces data,
and no check covers it.

Four Web Analytics properties sit on the account `8c551e84b4d76e31e0f0634dee2ad4a7`. The `site_token`
is the value the beacon must carry; it appears in the public page source, so it is an identifier, not
a secret. The `site_tag` is what the dashboard shows first, and putting it in the snippet is the
mistake that cost three sites two days of data (see `docs/checks.md`).

| property | what it is | site_tag | site_token | in the daily numbers |
|---|---|---|---|---|
| yallarussi.com | Russian phrases for Arabic-speaking hotel and restaurant staff | `aba3574b4bc94c82934bc36409c963b1` | `1f87ada4d92d4800aeaab8cc83a2dbcc` | yes |
| emtehanaty.com | Egyptian school exam papers and revision material | `683b8ec3cae1435eb88e68a5fa929f69` | `4e5d6c39f459497b80632b430cef2449` | yes |
| mintkash.com (+ app.mintkash.com) | Egyptian cashback app: site, guides, and the app itself | `cc17feb7e5a2454683400b998316a971` | `93c859c2aba34ed998734e6318da3495` | yes |
| quickkit-a0d.pages.dev | **QuickKit** — free browser tools, Arabic and English, 20+ tools | `2b7b4ee9bc664f3095af41acda56b2bf` | `47cf2a9bbcf84e36a12e67c70ac3d978` | **no** |

## QuickKit, specifically

Basel pasted a build prompt for an online-tools platform on 2026-12-21; it went live the same day as
a static Cloudflare Pages project, bilingual, no domain bought. It is a fourth live property and it
is **not** in `scripts/cf-dump.js` or `site-numbers.py`, which cover the three zones only: a Pages
project has no zone, so its traffic never appears in that dump. Its visits are readable from the RUM
dataset by site tag, which is how it was found — it was the only property on the account recording
rows on 22, 23 and 24 December.

Until it is added to the numbers, any report that says "the three sites" is leaving a live site out.
Say "the three zone sites" and name QuickKit separately rather than letting it disappear.
