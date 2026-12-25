# QuickKit — open, waiting on a build (2026-12-25)

Status file, not a closed item. Written so the next person does not have to rediscover any of it.

## What exists

- **Source:** `yallarussi/quickkit`, **private**, 7 commits, all dated 2026-12-21. Latest `770cb23`
  "v2: JSON formatter with line and column on a bad document…"; first "QuickKit: the Astro source,
  rescued from a temporary directory"; one commit says "the full source — 40 tools, not 20".
  3 branches. `src/` `public/` `scripts/` `tests/` `docs/`, `astro.config.mjs`, `package.json`
  (Astro ^5.6.0, @astrojs/react ^4.2.0), `package-lock.json`.
- **Live:** https://quickkit-a0d.pages.dev — 104 sitemap URLs = **92 tool pages (46 tools × AR/EN)**
  + 12 pages (home, tools index, FAQ, about, contact, privacy, terms…). Every page carries
  `noindex,nofollow`; `robots.txt` opens with "Not launched" and has no sitemap line on purpose.
- **Ads:** none. No `bauval.org`, no `adsterra`, no ad slot of any kind in the served HTML.
- **Deploy:** Cloudflare Pages project `quickkit`, `source: null` → **direct upload**, not linked to
  the repository. `scripts/deploy.sh` is the uploader. Latest deployment 2026-12-22 00:43 UTC.
- **Numbers:** a Pages project has no zone, so it has no request counts. Web Analytics: 1 visit a
  day on 22, 23 and 24 December (almost certainly our own checks). It is now included in
  `numbers/<day>.json` as `kind: pages` so it stops being invisible.

## What is open

**Nobody has built the source and compared it with what is deployed.** The live site may be older
or newer than `main`; nobody knows, and that is the whole gap. Everything below waits on one build:

1. `npm ci && npm run build` → how many pages, and how many tools.
2. Run the 9 test files (`tests/ar.test.mjs`, `tests/batch1..batch8.test.mjs`).
3. Compare that output with the 104 live URLs.
4. Only if it matches and the tests pass: link the Pages project to the repository, deploy from the
   commit, and then launch as one commit (`SITE_INDEXABLE = true`, robots `Allow` + sitemap line,
   confirm `noindex` is gone from all pages).

## Why it is not done here

This environment has no credential for a private repository: `git clone` answers
`could not read Username for 'https://github.com'`. Guessing a build result was the alternative and
it is worse than waiting.

## One line for whoever has the clone

`package.json` has `dev`/`build`/`preview` and **no `test` script**, so the 9 test files are
orphaned. Add:

    "test": "node --test tests/"

and run `npm ci && npm test && npm run build` before comparing with the live site.
