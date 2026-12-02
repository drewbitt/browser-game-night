#!/usr/bin/env python3
"""Test HTTP classification and updates to archived link results."""
import json, sys, threading, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from socket import EAI_NONAME, gaierror
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import verify  # noqa: E402

PAGES = {
    "/ok": (200, "<title>Game Night - play with friends</title>"),
    "/gate": (200, "<title>Just a moment...</title>"),
    "/casino": (200, "<title>Best Casino Bonus 2026</title>"),
    "/sloth": (200, "<title>Sloth Party Game - play free</title>"),
    "/de": (200, "<title>Was ist total bei sportwetten Verkauf</title>"),
    "/tomb": (200, "<title>Game Night (2005&ndash;2023)</title>\n<p>We have shut down.</p>"),
    "/hotstreak": (200, "<title>Hot Streak! A slot-car racing game</title>"),
    "/empty": (200, ""),
    "/404": (404, "<title>Not found</title>"),
    "/410": (410, ""),
    "/500": (500, ""),
    "/429": (429, ""),
    "/403": (403, ""),
    "/406": (406, ""),
}


class H(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/redirect":
            self.send_response(302); self.send_header("Location", "/ok"); self.end_headers(); return
        if self.path == "/offsite":
            self.send_response(302); self.send_header("Location", f"http://localhost:{self.server.server_address[1]}/ok")
            self.end_headers(); return
        if self.path == "/hang":
            time.sleep(3); return
        code, body = PAGES.get(self.path, (404, ""))
        b = body.encode()
        self.send_response(code); self.send_header("Content-Type", "text/html"); self.end_headers()
        self.wfile.write(b)

    def log_message(self, *a):
        pass


srv = ThreadingHTTPServer(("127.0.0.1", 0), H)
port = srv.server_address[1]
threading.Thread(target=srv.serve_forever, daemon=True).start()
base = f"http://127.0.0.1:{port}"

fails = 0


def check(label, got, want):
    global fails
    if got != want:
        fails += 1
        print(f"FAIL {label}: got {got}, want {want}")
    else:
        print(f"  ok {label} = {got}")


for path, want in [
    ("/ok", "ok"), ("/gate", "flaky"), ("/casino", "hijack"), ("/sloth", "ok"), ("/de", "hijack"), ("/tomb", "closed"),
    ("/hotstreak", "ok"), ("/empty", "ok"), ("/404", "dead"), ("/410", "dead"),
    ("/offsite", "moved"), ("/500", "flaky"), ("/429", "flaky"), ("/403", "flaky"), ("/406", "flaky"),
    ("/redirect", "ok"),
]:
    check(path, verify.probe(base + path, timeout=5)[0], want)

check("/hang (timeout)", verify.probe(base + "/hang", timeout=1)[0], "flaky")

srv2 = ThreadingHTTPServer(("127.0.0.1", 0), H)
dead_port = srv2.server_address[1]
srv2.server_close()
check("connection refused", verify.probe(f"http://127.0.0.1:{dead_port}/", timeout=3)[0], "dead")
with patch.object(verify, "fetch", side_effect=gaierror(EAI_NONAME, "Name or service not known")):
    check("bad domain", verify.probe("https://bad.example/")[0], "dead")
with patch.object(verify.urllib.request, "urlopen") as urlopen:
    verify.fetch("https://apps.apple.com/us/app/example/id123", timeout=5, transport="urllib")
    check("App Store probe skips the iPhone user agent", urlopen.call_args.args[0].get_header("User-agent"), None)

archive = [{"url": base + "/ok", "why": "same rules as the main entry", "status": "dupe",
            "probe": {"status": "moved", "http": 200, "redirect": "old.example"}}]
check("archive probe counts", verify.probe_rows(archive, archived=True), {"ok": 1})
check("archive keeps the exclusion and latest probe",
      archive[0], {"url": base + "/ok", "why": "same rules as the main entry", "status": "dupe",
                   "probe": {"status": "ok", "http": 200}})

# live regression: the two domains this repo documented as resold
# informational only: a test that depends on someone else's domain will eventually break CI
for host in ("https://www.boiteajeux.net/", "http://www.michaelschacht.net/"):
    try:
        got = verify.probe(host, timeout=15)[0]
        print(f"  info {host} -> {got}" + ("" if got == "hijack" else "  (expected hijack; domain may have changed hands again)"))
    except Exception as e:
        print(f"  info {host} unreachable: {e}")

# data invariants
data = json.loads((Path(__file__).resolve().parent.parent / "data/games.json").read_text())
cats = {c for c, _ in __import__("render").CATS}
modes = set(__import__("render").MODE)
provs = set(__import__("render").PROV)
names = [g["name"] for g in data["games"]]
urls = [g["url"].rstrip("/").lower() for g in data["games"]]

for g in data["games"]:
    if g["category"] not in cats:
        fails += 1; print(f"FAIL unknown category {g['category']!r} on {g['name']} (row vanishes silently)")
    if g["mode"] not in modes:
        fails += 1; print(f"FAIL unknown mode {g['mode']!r} on {g['name']}")
    if g["provenance"] not in provs:
        fails += 1; print(f"FAIL unknown provenance {g['provenance']!r} on {g['name']}")
    if not g["url"].startswith("https://") and "brettspielwelt" not in g["url"]:
        fails += 1; print(f"FAIL not https: {g['name']} {g['url']}")
    if not g.get("notes"):
        fails += 1; print(f"FAIL empty notes: {g['name']}")
    for field in ("players", "notes", "name"):
        if "|" in str(g[field]):
            fails += 1; print(f"FAIL pipe in {field} breaks the table: {g['name']}")

dupes = {n for n in names if names.count(n) > 1}
if dupes:
    fails += 1; print(f"FAIL duplicate names: {dupes}")
dupe_urls = {u for u in urls if urls.count(u) > 1}
if dupe_urls:
    fails += 1; print(f"FAIL duplicate urls: {dupe_urls}")

print(f"\n{'FAILED ' + str(fails) if fails else 'all checks passed'}")
sys.exit(1 if fails else 0)
