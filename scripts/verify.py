#!/usr/bin/env python3
"""Probe every link in data/games.json and record what happened.

  ok      -> 200 with no known warning signs
  moved   -> 200 on another domain
  hijack  -> 200 and the title suggests gambling or adult spam
  closed  -> 200 and the page appears to announce a shutdown
  dead    -> 404, 410, 451, NXDOMAIN, connection refused
  flaky   -> timeout, other HTTP response, or bot wall

Usage: verify.py [--dead]   (--dead also re-probes the recorded dead list)
"""
import html
import json
import re
import ssl
import sys
import datetime
import os
import threading
import urllib.request
import urllib.error
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import urlsplit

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

# urllib presents TLS1.3 with no h2 ALPN and a cipher list no browser has
# (ja4 t13d171100_...), so WAFs can tell it apart. impit sends Chrome 136's fingerprint
# (t13d1516h2_...). Optional, and measured: on these 94 links from GitHub runners the two
# transports disagreed 0 times, so CI does not install it. Run --compare if a site starts
# reporting flaky and the cause might be fingerprinting rather than a JS challenge.
TRANSPORT = os.environ.get("VERIFY_TRANSPORT", "auto")
if TRANSPORT != "urllib":
    try:
        import impit
    except ImportError:
        impit = None
else:
    impit = None
_local = threading.local()


def client():
    if impit is None:
        return None
    c = getattr(_local, "client", None)
    if c is None:
        c = _local.client = impit.Client(browser="chrome136", follow_redirects=True)
    return c


def fetch(url: str, timeout: float, transport: str = "auto"):
    """Return (status_code, body, final_url). Raises only if every transport fails."""
    c = None if transport == "urllib" else client()
    if c is not None:
        try:
            r = c.get(url, timeout=timeout)
            return r.status_code, r.text, str(r.url)
        except Exception:
            pass                      # one transport's quirk is not proof of death
    # iPhone requests to the App Store get an app-only redirect instead of the web listing.
    headers = {} if urlsplit(url).hostname == "apps.apple.com" else UA
    r = urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=timeout, context=CTX)
    return r.status, r.read(80000).decode("utf8", "ignore"), r.geturl()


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


def probe(url: str, timeout: float = 20, transport: str = "auto"):
    """Return (status, http_code, title, final_regdom)."""
    try:
        code, body, final_url = fetch(url, timeout, transport)
    except urllib.error.HTTPError as e:
        code, body, final_url = e.code, "", None
    except Exception as e:  # DNS, refused, timeout, TLS
        msg = str(e)
        dead = ("Name or service not known" in msg or "No address associated" in msg
                or "Name does not resolve" in msg or "Connection refused" in msg)
        return ("dead" if dead else "flaky"), 0, type(e).__name__, None
    if code in (404, 410, 451):
        return "dead", code, "", None
    if code != 200:
        return "flaky", code, "", None
    title = title_of(body)
    final = regdom(final_url) if final_url else None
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
    return status, code, title, final


def probe_rows(rows, key="url", timeout=20, workers=16, *, archived=False):
    """Update link results and return counts without replacing archive decisions."""
    if not rows:
        return {}
    with ThreadPoolExecutor(max_workers=min(workers, max(1, len(rows)))) as ex:
        results = list(ex.map(lambda r: probe(r[key], timeout), rows))
    counts = {}
    for row, (status, code, title, final) in zip(rows, results):
        result = row.setdefault("probe", {}) if archived else row
        result["status"], result["http"] = status, code
        if status == "moved":
            result["redirect"] = final
        else:
            result.pop("redirect", None)
        counts[status] = counts.get(status, 0) + 1
    return counts


def main(argv) -> int:
    data = json.loads(DATA.read_text())
    today = datetime.datetime.now(datetime.timezone.utc).date().isoformat()
    checked_rows = [("", "url", data["games"])]
    counts = probe_rows(data["games"])
    for g in data["games"]:
        g["last_checked"] = today
    for key, field, workers in (("apps", "url", 8), ("sdj2026", "where", 4)):
        rows = [r for r in (data.get(key) or []) if r.get(field)]
        checked_rows.append((key, field, rows))
        for status, n in probe_rows(rows, key=field, timeout=15, workers=workers).items():
            counts[f"{key}_{status}"] = n
        if key == "apps":
            for a in data["apps"]:
                a["last_checked"] = today
    dead = data.get("dead") or []
    if "--dead" in argv:
        rez = probe_rows(dead, timeout=10, archived=True)
        for d in dead:
            d["probe"]["last_checked"] = today
        for k, v in rez.items():
            counts[f"deadlist_{k}"] = v
    DATA.write_text(json.dumps(data, indent=1, ensure_ascii=False) + "\n")
    print(f"{today}: " + ", ".join(f"{k}={v}" for k, v in sorted(counts.items())))
    for section, field, rows in checked_rows:
        label = f"{section} " if section else ""
        for row in rows:
            if row["status"] != "ok":
                extra = f" -> {row['redirect']}" if row.get("redirect") else ""
                print(f"  {label}{row['status']:6} {row['http']:>3} {row[field]}{extra}")
    if "--dead" in argv:
        for d in dead:
            if d["probe"]["status"] == "ok" and d["status"] not in ("dupe", "solo"):
                print(f"  archived link returned 200, review by hand: {d['url']}")
    if "--compare" in argv:
        if impit is None:
            print("compare: impit not installed, nothing to compare")
        else:
            diff = [(g["name"], g["url"],
                     probe(g["url"], 15, "urllib")[0], probe(g["url"], 15, "impit")[0])
                    for g in data["games"]]
            diff = [d for d in diff if d[2] != d[3]]
            print(f"compare: {len(diff)} of {len(data['games'])} differ between urllib and impit")
            for name, url, a, b in diff:
                print(f"  {name}: urllib={a} impit={b} {url}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
