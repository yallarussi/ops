# ops

مهام مجدولة لمواقع يلا روسي، على GitHub Actions. الريبو عام عن قصد: Actions مجاني وغير محدود على المستودعات العامة.

| Workflow | إمتى | بيعمل إيه |
|---|---|---|
| `uptime` | كل ساعة (`:17`) | بيتأكد إن yallarussi.com و emtehanaty.com و mintkash.com بيرجعوا 200، ولو واحد وقع بيفتح Issue (أو بيعلّق على الـIssue المفتوح لو المشكلة مستمرة) |
| `mintkash-push` | كل يوم 08:05 القاهرة | بينادي `https://app.mintkash.com/api/push/run?token=...` عشان الإشعارات اليومية تطلع من غير ما حد يفتح التطبيق |
| `indexnow` | كل يوم 07:40 القاهرة | بيقرا sitemap الموقعين كامل، وبيبعت **الجديد بس** لـ IndexNow؛ الحالة محفوظة في `indexnow-state.json` (شكلها: `submitted: {url: {indexnow: {code, at}}}`) وبتتكومّت في الريبو بعد كل تشغيل |

## الأسرار

كل المفاتيح في **Settings → Secrets and variables → Actions**، ومفيش أي مفتاح في الكود ولا في أي commit:

| السر | ليه |
|---|---|
| `MINTKASH_PUSH_TOKEN` | توكن الـpush في مينتكاش |
| `INDEXNOW_KEY` | مفتاح IndexNow (لازم ملف `<key>.txt` يكون منشور على أصل كل دومين) |

`GITHUB_TOKEN` بيتوفر تلقائيًا لكل تشغيل، وهو اللي بيفتح الـIssue في `uptime`.

## التشغيل اليدوي

كل workflow فيه `workflow_dispatch`، يعني تقدر تشغّله من تبويب Actions أو من سطر أوامر:

```bash
gh workflow run uptime --repo yallarussi/ops
gh workflow run indexnow --repo yallarussi/ops
gh workflow run mintkash-push --repo yallarussi/ops
```

## الأرقام: من فين بتيجي، وإيه اللي مش شغال

`scripts/site-numbers.py` ليه مسارين، وواحد منهم بس بيشتغل دلوقتي:

1. **الشغال: `--dump`** — `scripts/cf-dump.js` بيتنفذ جوه جلسة Cloudflare dashboard في متصفح، بيكتب `dump.json`، والسكريبت بيقراه. ده مصدر كل ملف في `numbers/` بتاريخ ٢٠٢٦-١٢-١٩ و٢٠٢٦-١٢-٢٠.
2. **المش شغال: مسار `CLOUDFLARE_API_TOKEN`** — التوكن اللي في الـvault (توكن مينتكاش) **مش عنده `com.cloudflare.api.account.zone.analytics.read`**، فكل استعلام بيرجع permission error. قبل ٢٢ ديسمبر كان السكريبت بيكتب **تقرير أصفار كامل** في الحالة دي ويحفظه في `numbers/`. دلوقتي بيجمع الأخطاء، بيطبعها، وبيرجع 2 **من غير ما يكتب أي ملف**.

**يعني: أي صفر في الأرقام، اتأكد الأول إنه قياس مش صلاحية.** الصفر اللي جاي من permission error شكله زي يوم هادي بالظبط.

`scripts/beacon-check.py` بوابة تانية لنفس السبب: صفحة من غير بيكن مش مكسورة للزائر، فمفيش حاجة بتمسكها غير فحص بعد كل ديبلوي. `python3 scripts/beacon-check.py` — exit 1 لو أي صفحة فشلت.
