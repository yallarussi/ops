#!/usr/bin/env python3
"""Daily competitor snapshot: homepage fingerprint + sitemap page count.

Writes competitors-state.json (machine state) and appends one block to
competitors-log.md. On Fridays it opens a weekly summary Issue.
Standard library only. No secrets in the code: the token comes from env.
"""
import json, os, re, hashlib, datetime, urllib.request, urllib.error, urllib.parse

SITES = [
    {"name": "almanahj-eg", "url": "https://www.almanahj.com/eg/", "track": "exam-eg"},
    {"name": "russianforfree", "url": "https://russianforfree.com/", "track": "russian"},
    {"name": "learnrussianstepbystep", "url": "https://learnrussianstepbystep.com/", "track": "russian"},
    {"name": "masterrussian", "url": "https://www.masterrussian.com/", "track": "russian"},
    {"name": "mezhdunami", "url": "https://mezhdunami.org/", "track": "russian"},
]
UA = "yallarussi-competitor-monitor/1.0 (+https://yallarussi.com)"
STATE = "competitors-state.json"
LOG = "competitors-log.md"
CAIRO = datetime.timezone(datetime.timedelta(hours=2))


def fetch(url, timeout=30):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "*/*"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.status, r.read(), r.headers.get("Content-Type", "")


def text_fingerprint(html):
    body = re.sub(r"<script.*?</script>|<style.*?</style>", " ", html, flags=re.S | re.I)
    body = re.sub(r"<[^>]+>", " ", body)
    body = re.sub(r"\s+", " ", body).strip()
    return hashlib.sha256(body.encode("utf-8", "replace")).hexdigest()[:16], len(body)


def count_locs(url):
    """Return (page_count, sample, child_sitemaps) for one sitemap document."""
    status, body, _ = fetch(url)
    text = body.decode("utf-8", "replace")
    locs = re.findall(r"<loc>\s*([^<\s]+)\s*</loc>", text)
    if not locs:
        return None, [], []
    if "<sitemapindex" in text.lower():
        return None, [], locs[:30]
    return len(locs), locs[:3], []


def sitemap_info(base):
    tried = []
    for cand in (urllib.parse.urljoin(base, "/sitemap.xml"),
                 urllib.parse.urljoin(base, "/sitemap_index.xml")):
        try:
            n, sample, children = count_locs(cand)
        except Exception as e:
            tried.append(f"{cand}: {type(e).__name__}")
            continue
        if n:
            return {"count": n, "source": cand, "sample": sample}
        if children:
            total, first = 0, []
            for child in children:
                try:
                    cn, csample, _ = count_locs(child)
                except Exception:
                    continue
                if cn:
                    total += cn
                    first = first or csample
            if total:
                return {"count": total, "source": cand + " (index of %d)" % len(children), "sample": first}
        tried.append(f"{cand}: no <loc>")
    try:
        status, body, _ = fetch(urllib.parse.urljoin(base, "/robots.txt"))
        if status == 200:
            for sm in re.findall(r"(?im)^\s*sitemap:\s*(\S+)", body.decode("utf-8", "replace"))[:3]:
                try:
                    n, sample, _ = count_locs(sm)
                except Exception:
                    continue
                if n:
                    return {"count": n, "source": sm, "sample": sample}
    except Exception:
        pass
    return {"count": None, "source": None, "note": "; ".join(tried[:2]) or "no sitemap"}


def snapshot():
    day = datetime.datetime.now(CAIRO).date().isoformat()
    out = {"date": day, "sites": {}}
    for s in SITES:
        rec = {"track": s["track"], "url": s["url"]}
        try:
            status, body, ctype = fetch(s["url"])
            html = body.decode("utf-8", "replace")
            fp, tlen = text_fingerprint(html)
            title = re.search(r"<title[^>]*>(.*?)</title>", html, re.S | re.I)
            rec.update({"status": status, "bytes": len(body), "text_len": tlen,
                        "fingerprint": fp,
                        "title": re.sub(r"\s+", " ", title.group(1)).strip()[:160] if title else ""})
        except urllib.error.HTTPError as e:
            rec.update({"status": e.code, "error": f"HTTP {e.code}"})
        except Exception as e:
            rec.update({"status": 0, "error": type(e).__name__})
        sm = sitemap_info(s["url"])
        rec["sitemap_pages"] = sm.get("count")
        rec["sitemap_source"] = sm.get("source")
        if sm.get("count") is None:
            rec["sitemap_note"] = sm.get("note", "not available")
        out["sites"][s["name"]] = rec
    return out


def diff_block(today, prev):
    lines = [f"## {today['date']}", "",
             "| site | track | http | bytes | sitemap pages | change |",
             "| --- | --- | --- | --- | --- | --- |"]
    for name, cur in today["sites"].items():
        old = (prev or {}).get("sites", {}).get(name, {})
        bits = []
        if old:
            if old.get("status") != cur.get("status"):
                bits.append(f"http {old.get('status')} -> {cur.get('status')}")
            if old.get("bytes") and cur.get("bytes"):
                d = cur["bytes"] - old["bytes"]
                if abs(d) >= max(500, int(old["bytes"] * 0.02)):
                    bits.append(f"size {d:+d} B")
            if old.get("fingerprint") and cur.get("fingerprint") and old["fingerprint"] != cur["fingerprint"]:
                if abs((cur.get("text_len") or 0) - (old.get("text_len") or 0)) >= 100:
                    bits.append("homepage changed")
            if old.get("sitemap_pages") is not None and cur.get("sitemap_pages") is not None:
                d = cur["sitemap_pages"] - old["sitemap_pages"]
                if d:
                    bits.append(f"pages {d:+d}")
        else:
            bits.append("first snapshot")
        pages = cur.get("sitemap_pages")
        lines.append(f"| {name} | {cur.get('track')} | {cur.get('status')} | {cur.get('bytes', '-')} | "
                     f"{pages if pages is not None else 'n/a'} | "
                     f"{', '.join(bits) if bits else 'no change'} |")
    lines.append("")
    return "\n".join(lines)


def weekly_summary(state):
    hist = state.get("history", [])
    if len(hist) < 2:
        return "Not enough history yet for a weekly summary."
    last, week_ago = hist[-1], hist[max(0, len(hist) - 8)]
    lines = [f"Comparison {week_ago['date']} -> {last['date']}:", ""]
    for name, cur in last["sites"].items():
        old = week_ago["sites"].get(name, {})
        sp_old, sp_new = old.get("sitemap_pages"), cur.get("sitemap_pages")
        pages = f"{sp_old} -> {sp_new}" if (sp_old is not None or sp_new is not None) else "n/a"
        changed = ("homepage changed"
                   if old.get("fingerprint") and cur.get("fingerprint") and old["fingerprint"] != cur["fingerprint"]
                   else "homepage unchanged")
        lines.append(f"- **{name}** ({cur.get('track')}): pages {pages} · {changed} · http {cur.get('status')}")
    return "\n".join(lines)


def open_weekly_issue(body):
    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    repo = os.environ.get("GITHUB_REPOSITORY")
    if not token or not repo:
        print("no token/repo: skipping weekly issue")
        return None
    payload = json.dumps({
        "title": f"Weekly competitor summary - {datetime.datetime.now(CAIRO).date().isoformat()}",
        "body": body,
    }).encode()
    req = urllib.request.Request(
        f"https://api.github.com/repos/{repo}/issues", data=payload, method="POST",
        headers={"Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json",
                 "Content-Type": "application/json", "User-Agent": UA})
    with urllib.request.urlopen(req, timeout=30) as r:
        data = json.loads(r.read())
    print("issue:", data.get("html_url"))
    return data.get("html_url")


def main():
    state = {"history": []}
    if os.path.exists(STATE):
        state = json.load(open(STATE, encoding="utf-8"))
    hist = state.get("history", [])
    today = snapshot()
    prev = hist[-1] if hist else None
    block = diff_block(today, prev)
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(block + "\n")
    hist.append(today)
    state["history"] = hist[-60:]
    state["last_run"] = today["date"]
    json.dump(state, open(STATE, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(block)
    if os.environ.get("FORCE_WEEKLY") == "true" or datetime.datetime.now(CAIRO).weekday() == 4:
        open_weekly_issue(weekly_summary(state))


if __name__ == "__main__":
    main()
