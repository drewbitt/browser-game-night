#!/usr/bin/env python3
"""Probe every link in data/games.json and record status.

Rules (see README "How this list stays current"):
  ok      -> 200 and the page looks like the game
  hijack  -> 200 but the title says casino/betting/adult: domain resold
  dead    -> 404, 410, NXDOMAIN, connection refused
  flaky   -> timeout, 403, 429, 5xx: NOT proof of death, retested next run
"""
import json, re, ssl, sys, datetime
import urllib.request, urllib.error
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data" / "games.json"
UA = {"User-Agent": "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) "
                    "AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1"}
BAD_TITLE = re.compile(
    r"\b(?:casino|kasino|spielbank|glücksspiel|sportwetten|wettanbieter|sportsbook|bookmaker"
    r"|betting|free spins|slot machine|online slots|paris sportifs|apuestas|scommesse|azzardo"
    r"|porn|escort|viagra|cialis|rehab)\b",
    re.I,
)
GATE = re.compile(r"just a moment|one moment, please|attention required|access denied|captcha|verify you are human|cloudflare", re.I)
CTX = ssl.create_default_context()
CTX.check_hostname = False
CTX.verify_mode = ssl.CERT_NONE


def probe(url: str, timeout: float = 20):
    try:
        r = urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=timeout, context=CTX)
        body = r.read(80000).decode("utf8", "ignore")
        m = re.search(r"<title[^>]*>(.*?)</title>", body, re.S | re.I)
        title = re.sub(r"\s+", " ", m.group(1)).strip() if m else ""
        if BAD_TITLE.search(title):
            status = "hijack"
        elif GATE.search(title):
            status = "flaky"          # bot wall, not proof of death
        else:
            status = "ok"
        return status, r.status, title[:100]
    except urllib.error.HTTPError as e:
        status = "dead" if e.code in (404, 410, 451) else "flaky"
        return status, e.code, ""
    except Exception as e:  # DNS, refused, timeout, TLS
        name = type(e).__name__
        msg = str(e)
        dead = ("Name or service not known" in msg or "No address associated" in msg
                or "Connection refused" in msg or "EOF occurred" in msg
                or "Name does not resolve" in msg)
        return ("dead" if dead else "flaky"), 0, name


def main() -> int:
    data = json.loads(DATA.read_text())
    games = data["games"]
    today = datetime.datetime.now(datetime.timezone.utc).date().isoformat()
    with ThreadPoolExecutor(max_workers=16) as ex:
        results = list(ex.map(lambda g: probe(g["url"]), games))
    counts = {}
    for g, (status, code, title) in zip(games, results):
        g["status"], g["http"], g["last_checked"] = status, code, today
        counts[status] = counts.get(status, 0) + 1
    apps = data.get("apps") or []
    with ThreadPoolExecutor(max_workers=8) as ex:
        ares = list(ex.map(lambda a: probe(a["url"]), apps))
    for a, (status, code, title) in zip(apps, ares):
        a["status"], a["http"], a["last_checked"] = status, code, today
        counts["app_" + status] = counts.get("app_" + status, 0) + 1
    award = [w for w in (data.get("sdj2026") or []) if w.get("where")]
    if award:
        with ThreadPoolExecutor(max_workers=4) as ex:
            wres = list(ex.map(lambda w: probe(w["where"], timeout=15), award))
        for w, (status, code, title) in zip(award, wres):
            w["status"], w["http"] = status, code
            counts["award_" + status] = counts.get("award_" + status, 0) + 1
    DATA.write_text(json.dumps(data, indent=1, ensure_ascii=False) + "\n")
    print(f"{today}: " + ", ".join(f"{k}={v}" for k, v in sorted(counts.items())))
    for g in games:
        if g["status"] != "ok":
            print(f"  {g['status']:6} {g['http']:>3} {g['url']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
