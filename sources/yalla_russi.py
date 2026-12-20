# -*- coding: utf-8 -*-
"""Source adapter: يلا روسي (yallarussi.com).

The site publishes its own phrase data at /data/phrases.json and its own
recordings at /audio/<phrase-id>.mp3. This module reads both so a spec can be
filled from the site instead of retyped by hand.

Note on ids: the site re-keyed phrases to <section>-<NNN> on 20 Dec 2026, but the
audio files are still named by the OLD id (ap02, c32, t13 ...). phrases.json
carries the old id, so build audio URLs from the id that file gives you.
"""
import json, urllib.request

SITE = "https://yallarussi.com"
PHRASES = SITE + "/data/phrases.json"


def _get(url):
    with urllib.request.urlopen(url, timeout=30) as r:
        return r.read()


def load():
    """Return the site's phrases as a list of dicts: id, ru, tr, ar, en, page."""
    raw = json.loads(_get(PHRASES).decode("utf-8"))
    out = []
    for row in raw:
        # rows are [id, ru, tr, ar, en, page]
        pid, ru, tr, ar, en, page = (list(row) + [""] * 6)[:6]
        out.append({"id": pid, "ru": ru, "tr": tr, "ar": ar, "en": en, "page": page})
    return out


def find(ru_contains, phrases=None):
    """Find one phrase by a fragment of its Russian text."""
    for p in phrases or load():
        if ru_contains.lower() in p["ru"].lower():
            return p
    raise SystemExit(f"not found on the site: {ru_contains!r}")


def audio_url(phrase):
    return f"{SITE}/audio/{phrase['id']}.mp3"


def section_of(phrase):
    """The page path doubles as the situation, e.g. /الروسية-في-المطار-والجوازات."""
    page = (phrase.get("page") or "").strip("/")
    return page.split("/")[-1] if page else ""
