# video-factory

Turns a site's own content into vertical short videos: **1080x1920, 15-25 seconds, ready to post.**

Built for the ops repo. First source: **يلا روسي** (yallarussi.com) - the phrase library with its own recordings.

It **generates video files only**. It does not post, and it does not touch views, followers or engagement. Publishing stays manual.

## Why it exists

The owner asked for "a GitHub tool to increase TikTok views". Fake views (bots, panels, engagement pods) inflate a number, bring no visitors and get the account banned. This does the honest version of the same job: real content, produced fast enough to post every day.

## What one video looks like

| time | scene | what is on screen |
|---|---|---|
| 0.0-3.6s | hook | a situation in Egyptian Arabic, big type. No logo, no title card. |
| 3.6-8.9s | phrase | the Russian phrase large, the site's own recording playing, the Egyptian pronunciation under it |
| 8.9-12.2s | repeat | the same card with the meaning lifted, audio again |
| 12.2-15.3s | cta | the offer and the site address |

Slow push-in on every scene, fade between scenes, gold progress bar along the bottom.

## The rules it enforces

- **Arabic is shaped, not typed.** Cards are drawn with PIL + libraqm (`direction="rtl"`), so letters join. A raw string through drawtext would break them, which is worse than no video.
- **Transliteration uses Noto Sans Arabic.** Cairo's ڤ reads as ق at video size - a real bug that shipped once as "qash" for "vash".
- **Every line is measured before it is drawn.** If a line cannot fit inside the safe width after shrinking and wrapping, the build fails instead of shipping clipped text.
- **Audio is the site's own recording.** Never synthesised speech.
- **The hook is written by hand, per video.** That is the part that makes it not look auto-generated; do not generate it.

## Run it

```bash
python3 factory.py --spec specs/01-airport-passport.json   # one video
python3 factory.py --all                                   # every spec in specs/
```

Needs Python 3 with Pillow (built with raqm), and ffmpeg on PATH.

Output: `out/<id>.mp4` and `out/<id>-stills.png` (four frames, for the visual check before posting).

## A spec

```json
{
  "id": "01-airport-passport",
  "source": "yalla-russi",
  "section": "في المطار",
  "ru": "Ваш паспорт, пожалуйста.",
  "tr": "ڤَاشْ پَاسْپُورْتْ، بَاژَالُوسْتَا",
  "ar": "الجواز لو سمحت",
  "hook": "أول جملة في أي مطار روسي. اللي مفهمهاش، بيرجع الطابور تاني.",
  "audio": "https://yallarussi.com/audio/ap02.mp3",
  "cta": ["سبع أيام كاملة", "yallarussi.com", "مجاناً ومن غير تسجيل"]
}
```

`sources/yalla_russi.py` reads the site's own `phrases.json` so `ru`, `tr`, `ar` and the audio URL can be pulled from the source instead of retyped:

```python
from sources import yalla_russi as yr
p = yr.find("Ваш паспорт")
print(p["ru"], p["tr"], p["ar"], yr.audio_url(p))
```

## Layout

```
factory.py            build one video / all specs
render/cards.py       card rendering, measurement, fitting
sources/yalla_russi.py  reads the site's phrases + audio
specs/*.json          one file per video
assets/fonts/         Cairo (Arabic), Noto Serif (Russian), Noto Sans Arabic (transliteration)
out/                  rendered mp4s and stills
```

## Adding the other two sources

- **مينتكاش** - the money angle. What a person actually earns, as a number, with the withdrawal terms exactly as the site states them. Never promise an amount the app cannot pay.
- **امتحاناتي** - the paper is the value: "امتحان الفيزياء ٢٠٢٤ - نزّل الورقة كاملة مجانًا", with the paper's own first page as the background. Different shape; build it last.

Each gets a `sources/<site>.py` that returns the same fields (a headline, a body, an optional audio file, an optional background image), and a `render/` scene function if its layout differs.
