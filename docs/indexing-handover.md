# IndexNow + indexing monitoring: handover

Owner until 20 Dec 2026 15:17 (EET): indexing task agent agent-01MA777D852W55G0Y34QT2YGS5.
Handover target named by main: مكتب يلاروسي (agent-01MA6EDWF3JY2B2SCSF3RX1MKV).
Everything below is recorded on disk; nothing lives only in a transcript.

## 1. What is running now

**IndexNow, yallarussi.com** - all 2,760 URLs submitted and accepted (HTTP 200) by Bing,
Yandex and api.indexnow.org on 19 Dec 19:24 EET.
State: `/downloads/yalla-russi/indexing/state.json` (one row per URL, code per engine).
Runner: `/downloads/yalla-russi/indexing/submit.py` (`--new` = only URLs not yet accepted).
Key file (live): `https://yallarussi.com/763d04a5fbb99798a08eb917bef3fe37.txt`.

**IndexNow, emtehanaty.com** - 86 URLs ready, waiting on the key file
`1a33375eb08a67602ff2c67b44c06401.txt` to be deployed at the site root.
State: `/downloads/emtehanaty/indexnow/state.json`. Runner: `submit.py` in the same folder.
Once the key file answers 200, run `python3 submit.py --new` there once.

**Automatic delta submission** - wake `wakeschedule-01MA778VX62PZZYVVANAR5SQMJ`, hourly,
runs both `submit.py --new` and reports only when it submitted something. It dies with the
task agent; recreate it with `tools wake_schedule create --interval 60 --prompt ...`.

**Permanent option (not yet installed)** - `.github/workflows/indexnow.yml` + `scripts/indexnow.py`
in `/downloads/yalla-russi/indexing/handoff-v2/`, written for the yallarussi repo. It diffs
sitemap.xml per push and submits only new URLs, no commits back. Same shape works for
emtehanaty once its repo is known.

## 2. Search Console access

Cloud browser, config-a, already signed in to Search Console as paselabdallah4@gmail.com.
Properties: `sc-domain:yallarussi.com` and `sc-domain:emtehanaty.com`.
Open `https://search.google.com/search-console?resource_id=sc-domain%3A<domain>`.

To inspect one URL: type the URL into the header combobox ("فحص أي عنوان URL في <domain>"),
click "بحث", wait 8 seconds, read the page text. Do not click "طلب الفهرسة" more than the
daily allowance allows (see 4).

Verdict strings, exact:
- indexed: `عنوان URL متوفّر على محرّك بحث Google`
- not indexed: `عنوان URL غير متوفّر على محرّك بحث Google`
- reason (the common one): `تم اكتشاف الصفحة - لم تتم فهرستها حتى الآن` = Discovered, not crawled yet

## 3. Sample results, 19 Dec 2026

**yallarussi.com, 40 pages** (12 /نطق/ words, 8 letters, 10 phrases, 10 main pages):
10 indexed, 30 not.
- main Arabic pages: 9/10 indexed
- /نطق/ words: 0/12
- letters: 0/8
- phrases: 1/10
21 of the 30 gave the reason above: discovered through sitemap-words.xml, never crawled.
Full rows: `/downloads/yalla-russi/indexing/sample-results-2026-12-19.tsv`

**emtehanaty.com, 6 pages** (home, rights, a section page, 3 paper pages): 0 indexed.
Property is new, so the Pages report still says "بيانات المعالجة" (processing) for about a day.

## 4. Request indexing: stopped as a routine (decision, 20 Dec)

Measured on 20 Dec: one request went through for /app, and the very next attempt returned
`تم تجاوز الحصة` (quota exceeded). The allowance for this property is about one URL a day,
not ten. At that rate it cannot cover 3,157 URLs, so main's decision is to stop using it as a
routine and spend it only when a specific page matters for a campaign.

Do not report a verdict you did not read. On 20 Dec /pronounce gave conflicting readings
before and after the quota dialog and was left unconfirmed on purpose.

## 5. What actually moves "discovered but not indexed"

Time, and only time. The content lane already closed the structural side: zero orphan pages
across 3,181 URLs, the /عبارات/ hub with 732 phrases over 16 sections linked from the home
page and the nav bar, /en/phrases/ and /tr/phrases/ live, and the nav bar on 958 pages; every
word and letter page is linked. Request indexing is one URL a day, which is not a lever.
IndexNow covers Bing and Yandex instantly; Google has no equivalent.

The one number that matters when it appears: how many pages sit in
"Discovered - currently not indexed" in the Pages report. Both properties still showed
`بيانات المعالجة` (processing) at 10:24 and again at 13:22 on 20 Dec, roughly 20 hours after
the properties were registered. Expect the first real numbers within a day of that.

## 6. Next two runs (for the successor)

1. Daily: confirm the hourly submitter reported no failures; `python3 submit.py --new` on both
   sites if the wake is gone.
2. Every two days: 40-page sample on yallarussi (same four categories, different random seed),
   10-page sample on emtehanaty. Record verdicts in a dated TSV next to the old one.
3. Any page discovered-not-indexed that matters: request indexing within the daily allowance.
