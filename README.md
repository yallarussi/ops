# ops

مهام مجدولة لمواقع يلا روسي، على GitHub Actions. الريبو عام عن قصد: Actions مجاني وغير محدود على المستودعات العامة.

| Workflow | إمتى | بيعمل إيه |
|---|---|---|
| `uptime` | كل ساعة (`:17`) | بيتأكد إن yallarussi.com و emtehanaty.com و mintkash.com بيرجعوا 200، ولو واحد وقع بيفتح Issue (أو بيعلّق على الـIssue المفتوح لو المشكلة مستمرة) |
| `mintkash-push` | كل يوم 08:05 القاهرة | بينادي `https://app.mintkash.com/api/push/run?token=...` عشان الإشعارات اليومية تطلع من غير ما حد يفتح التطبيق |
| `indexnow` | كل يوم 07:40 القاهرة | بيقرا sitemap الموقعين كامل، وبيبعت **الجديد بس** لـ IndexNow؛ الحالة محفوظة في `indexnow-state.json` (شكلها: `submitted: {url: {indexnow: {code, at}}}`) وبتتكومّت في الريبو بعد كل تشغيل |
| `preflight` | كل ساعة (`:20`) | بيفحص التلات مواقع HTTP بس (من غير متصفح): الـads.txt بيرجع 200، الوحدة موجودة مرة واحدة، السلوت مش مخفي، البيكن موجود، وكل عائلة صفحات بتجيب الستايل شيت. بيفشل لو أي حاجة منهم وقعت — وده مقصود: الفشل هو التنبيه |
| `numbers` | كل يوم 06:10 القاهرة | بيسحب أرقام أمس من Cloudflare (`scripts/cf-dump.js` + `site-numbers.py`) وبيتكومّت في `numbers/`. محتاج `CLOUDFLARE_ANALYTICS_TOKEN` |
| `daily-report` | كل يوم 06:00 القاهرة | بيطبع `numbers/latest.json` كتقرير بأرقامها ووحداتها، وبياخد نقرات جوجل الأول لو فيه `numbers/<اليوم>-gsc.json`. بيرفض يطبع ملف أقدم من يومين |
| `competitors-daily` | كل يوم 06:20 القاهرة | لقطة يومية من المنافسين، وملخص أسبوعي في Issue |

## الأسرار

كل المفاتيح في **Settings → Secrets and variables → Actions**، ومفيش أي مفتاح في الكود ولا في أي commit:

| السر | ليه |
|---|---|
| `MINTKASH_PUSH_TOKEN` | توكن الـpush في مينتكاش |
| `INDEXNOW_KEY` | مفتاح IndexNow (لازم ملف `<key>.txt` يكون منشور على أصل كل دومين) |
| `CLOUDFLARE_ANALYTICS_TOKEN` | توكن قراءة تحليلات Cloudflare. `numbers.yml` بيمرّره للخطوة باسم `CLOUDFLARE_API_TOKEN` |

**مهم:** أي تشغيل لـ`numbers` من غير التوكن ده بيفشل برسالة `neither --dump nor CLOUDFLARE_API_TOKEN given`. الفشل ده مقصود ومش بيتخنّق: تشغيل بيعدّي من غير توكن معناه يوم من غير أرقام، وده أسوأ من تشغيل أحمر.

`GITHUB_TOKEN` بيتوفر تلقائيًا لكل تشغيل، وهو اللي بيفتح الـIssue في `uptime`.

## التشغيل اليدوي

كل workflow فيه `workflow_dispatch`، يعني تقدر تشغّله من تبويب Actions أو من سطر أوامر:

```bash
gh workflow run uptime --repo yallarussi/ops
gh workflow run indexnow --repo yallarussi/ops
gh workflow run mintkash-push --repo yallarussi/ops
gh workflow run preflight --repo yallarussi/ops
gh workflow run numbers --repo yallarussi/ops -f day=2026-12-22
gh workflow run daily-report --repo yallarussi/ops
```
