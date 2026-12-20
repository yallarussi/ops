#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""video-factory: build vertical (1080x1920) short videos from a site's own content.

Usage:
    python3 factory.py --spec specs/01-airport-passport.json
    python3 factory.py --all

A spec is JSON with the phrase, the hook, the audio URL and the call to action.
Output: out/<id>.mp4 plus out/<id>-stills.png for the visual check.
"""
import argparse, json, os, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "out")
sys.path.insert(0, HERE)
from render import cards  # noqa: E402

FPS = 30
D_HOOK, D_PHRASE, D_REPEAT, D_CTA = 3.6, 5.6, 3.6, 3.4
XFADE = 0.30
TOTAL = D_HOOK + D_PHRASE + D_REPEAT + D_CTA - 3 * XFADE


def sh(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        raise SystemExit("FAILED: " + " ".join(cmd) + "\n" + r.stderr[-3000:])
    return r


def fetch_audio(url, path):
    if os.path.exists(path) and os.path.getsize(path) > 1000:
        return path
    code = sh(["curl", "-s", "-L", "-o", path, "-w", "%{http_code}", url]).stdout.strip()
    if code != "200" or os.path.getsize(path) < 1000:
        raise SystemExit(f"REFUSED: audio {url} returned {code}")
    return path


def build(spec, keep_cards=False):
    os.makedirs(OUT, exist_ok=True)
    sid = spec["id"]
    cta = spec.get("cta") or ["سبع أيام كاملة", "yallarussi.com", "مجاناً ومن غير تسجيل"]
    scenes = [
        ("hook", cards.scene_hook(spec["hook"], spec.get("section"))),
        ("phrase", cards.scene_phrase(spec["ru"], spec["tr"], spec.get("ar", ""), spec.get("section", ""))),
        ("repeat", cards.scene_phrase(spec["ru"], spec["tr"], spec.get("ar", ""), spec.get("section", ""), emphasize=True)),
        ("cta", cards.scene_cta(*cta)),
    ]
    paths = {}
    for name, img in scenes:
        p = os.path.join(OUT, f"{sid}-{name}.png")
        img.save(p)
        paths[name] = p
    audio = fetch_audio(spec["audio"], os.path.join(OUT, f"{sid}.mp3"))

    durs = {"hook": D_HOOK, "phrase": D_PHRASE, "repeat": D_REPEAT, "cta": D_CTA}
    names = [n for n, _ in scenes]
    inputs = []
    for n in names:
        inputs += ["-loop", "1", "-t", str(durs[n] + 1), "-i", paths[n]]
    inputs += ["-i", audio]

    fc = []
    for i, n in enumerate(names):
        fc.append(f"[{i}:v]scale=2160:3840,zoompan=z='min(1+0.00055*on,1.055)'"
                  f":x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={int(durs[n]*FPS)}:s=1080x1920:fps={FPS},setsar=1[v{n}]")
    fc.append("[vhook]fade=t=in:st=0:d=0.22[vh]")
    fc.append(f"[vh][vphrase]xfade=transition=fade:duration={XFADE}:offset={D_HOOK-XFADE}[x1]")
    fc.append(f"[x1][vrepeat]xfade=transition=fade:duration={XFADE}:offset={D_HOOK+D_PHRASE-2*XFADE}[x2]")
    fc.append(f"[x2][vcta]xfade=transition=fade:duration={XFADE}:offset={D_HOOK+D_PHRASE+D_REPEAT-3*XFADE}[x3]")
    fc.append(f"[x3]drawbox=x=0:y=ih-12:w='iw*t/{TOTAL:.2f}':h=12:color=0xD9A441@0.85:t=fill,format=yuv420p[vout]")
    ai = len(names)
    fc.append(f"[{ai}:a]asplit=3[a1][a2][a3]")
    fc.append("[a1]adelay=400:all=1[d1]")
    fc.append("[a2]adelay=3800:all=1[d2]")
    fc.append("[a3]adelay=9200:all=1[d3]")
    fc.append(f"[d1][d2][d3]amix=inputs=3:normalize=0,alimiter=limit=0.95,apad=whole_dur={TOTAL:.2f}[aout]")

    mp4 = os.path.join(OUT, f"{sid}.mp4")
    sh(["ffmpeg", "-y", "-v", "error"] + inputs +
       ["-filter_complex", ";".join(fc), "-map", "[vout]", "-map", "[aout]",
        "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-pix_fmt", "yuv420p",
        "-r", str(FPS), "-c:a", "aac", "-b:a", "160k", "-t", str(TOTAL), "-movflags", "+faststart", mp4])

    stills = []
    for t in (1.2, D_HOOK + 1.2, D_HOOK + D_PHRASE + 1.0, TOTAL - 1.0):
        p = os.path.join(OUT, f"{sid}-f{int(t*10)}.png")
        sh(["ffmpeg", "-y", "-v", "error", "-ss", str(t), "-i", mp4, "-frames:v", "1", p])
        stills.append(p)
    sheet = os.path.join(OUT, f"{sid}-stills.png")
    from PIL import Image
    ims = [Image.open(p).resize((432, 768)) for p in stills]
    s = Image.new("RGB", (sum(i.width for i in ims) + 24, 768), (255, 255, 255))
    x = 0
    for i in ims:
        s.paste(i, (x, 0)); x += i.width + 8
    s.save(sheet)
    if not keep_cards:
        for p in paths.values():
            os.remove(p)
    return {"id": sid, "mp4": mp4, "stills": sheet, "seconds": round(TOTAL, 2)}


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--spec")
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--keep-cards", action="store_true")
    a = ap.parse_args()
    specs = []
    if a.all:
        for f in sorted(os.listdir(os.path.join(HERE, "specs"))):
            if f.endswith(".json"):
                specs.append(json.load(open(os.path.join(HERE, "specs", f), encoding="utf-8")))
    elif a.spec:
        specs.append(json.load(open(a.spec, encoding="utf-8")))
    else:
        raise SystemExit("need --spec FILE or --all")
    for sp in specs:
        print(json.dumps(build(sp, a.keep_cards), ensure_ascii=False))
