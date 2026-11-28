#!/usr/bin/env python3
"""Probe every link in data/games.json and record what happened.

  ok      -> 200 and the page still looks like a game site
  moved   -> 200, but the domain redirects somewhere else: parked or resold
  hijack  -> 200 and the title is gambling/adult spam: domain resold
  dead    -> 404, 410, 451, NXDOMAIN, connection refused
  flaky   -> timeout, 403, 429, 5xx, bot wall: NOT proof of death, retested next run

Usage: verify.py [--dead]   (--dead also re-probes the recorded dead list)
"""
import html
import json
import re
import ssl
import sys
import datetime
import urllib.request
import urllib.error
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data" / "games.json"
UA = {"User-Agent": "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) "
                    "AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1"}
BAD_TITLE = re.compile(
    r"\b(?:casino|kasino|spielbank|glücksspiel|sportwetten|wettanbieter|sportsbook|bookmaker"
    r"|betting|buchmacher|wettbüro|gokken|wedden|kansspel|bukmacher|free spins|slot machine"
    r"|online slots|paris sportifs|apuestas|scommesse|azzardo"
    r"|porn|escort|viagra|cialis|rehab)\b",
    re.I,
)
GATE = re.compile(r"just a moment|one moment, please|attention required|access denied"
                  r"|captcha|verify you are human|cloudflare", re.I)
TOMBSTONE = re.compile(r"shut(?:ting)? down|has closed|is closed|no longer (?:available|online|active)"
                       r"|discontinued|sunset|thanks for (?:the )?(?:memories|playing)", re.I)
YEAR_RANGE = re.compile(r"\((?:19|20)\d\d\s*[–—-]\s*((?:19|20)\d\d)\)")
TWO_PART_TLD = {"co.uk", "org.uk", "ac.uk", "com.au", "net.au", "co.nz", "co.jp", "com.br",
                "co.za", "com.mx", "co.in", "com.tr", "com.sg", "com.hk", "com.tw", "co.kr"}
CTX = ssl.create_default_context()
CTX.check_hostname = False
CTX.verify_mode = ssl.CERT_NONE


def regdom(url_or_host: str) -> str:
    """Registrable-ish domain: drops scheme, path, port, www, and two-part TLDs."""
    host = re.sub(r"^[a-z]+://", "", str(url_or_host).lower()).split("/")[0].split(":")[0]
    if host.startswith("www."):
        host = host[4:]
    parts = host.split(".")
    if len(parts) <= 2:
        return host
    if ".".join(parts[-2:]) in TWO_PART_TLD:
        return ".".join(parts[-3:])
    return ".".join(parts[-2:])


def title_of(body: str) -> str:
    m = re.search(r"<title[^>]*>(.*?)</title>", body, re.S | re.I)
    return re.sub(r"\s+", " ", html.unescape(m.group(1))).strip()[:100] if m else ""


def probe(url: str, timeout: float = 20):
    """Return (status, http_code, title, final_regdom)."""
    try:
        r = urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=timeout, context=CTX)
        body = r.read(80000).decode("utf8", "ignore")
        title = title_of(body)
        final = regdom(r.geturl())
        if BAD_TITLE.search(title):
            status = "hijack"
        elif GATE.search(title):
            status = "flaky"          # bot wall, not proof of death
        elif (TOMBSTONE.search(title) or (len(body) < 5000 and TOMBSTONE.search(body))
              or any(int(y) < datetime.date.today().year for y in YEAR_RANGE.findall(title))):
            status = "closed"         # 200, but the page says the site ended
        elif final and final != regdom(url):
            status = "moved"          # answering, but not on the domain listed
        else:
            status = "ok"
        return status, r.status, title, final
    except urllib.error.HTTPError as e:
        return ("dead" if e.code in (404, 410, 451) else "flaky"), e.code, "", None
    except Exception as e:  # DNS, refused, timeout, TLS
        msg = str(e)
        dead = ("Name or service not known" in msg or "No address associated" in msg
                or "Name does not resolve" in msg or "Connection refused" in msg
                or "EOF occurred" in msg or "Connection reset" in msg)
        return ("dead" if dead else "flaky"), 0, type(e).__name__, None


def probe_rows(rows, key="url", timeout=20, workers=16):
    """Probe dicts in place; returns per-status counts. keeps redirect target when moved."""
    if not rows:
        return {}
    with ThreadPoolExecutor(max_workers=min(workers, max(1, len(rows)))) as ex:
        results = list(ex.map(lambda r: probe(r[key], timeout), rows))
    counts = {}
    for row, (status, code, title, final) in zip(rows, results):
        row["status"], row["http"] = status, code
        if status == "moved":
            row["redirect"] = final
        else:
            row.pop("redirect", None)
        counts[status] = counts.get(status, 0) + 1
    return counts


def main(argv) -> int:
    data = json.loads(DATA.read_text())
    today = datetime.datetime.now(datetime.timezone.utc).date().isoformat()
    counts = probe_rows(data["games"])
    for g in data["games"]:
        g["last_checked"] = today
    for key, field, workers in (("apps", "url", 8), ("sdj2026", "where", 4)):
        rows = [r for r in (data.get(key) or []) if r.get(field)]
        for status, n in probe_rows(rows, key=field, timeout=15, workers=workers).items():
            counts[f"{key}_{status}"] = n
    dead = data.get("dead") or []
    if "--dead" in argv:
        rez = probe_rows(dead, timeout=10)
        counts["dead_" + "list"] = 0
        for k, v in rez.items():
            counts[f"deadlist_{k}"] = v
    DATA.write_text(json.dumps(data, indent=1, ensure_ascii=False) + "\n")
    print(f"{today}: " + ", ".join(f"{k}={v}" for k, v in sorted(counts.items())))
    for g in data["games"]:
        if g["status"] not in ("ok", "flaky"):
            extra = f" -> {g['redirect']}" if g.get("redirect") else ""
            print(f"  {g['status']:6} {g['http']:>3} {g['url']}{extra}")
    if "--dead" in argv:
        for d in dead:
            if d["status"] == "ok":
                print(f"  came back: {d['url']}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
