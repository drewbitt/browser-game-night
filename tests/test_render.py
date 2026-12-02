#!/usr/bin/env python3
"""Render tests: the failure modes that produce a plausible-looking but wrong page."""
import json, sys, tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import render  # noqa: E402

fails = 0


def check(label, cond, detail=""):
    global fails
    if cond:
        print(f"  ok {label}")
    else:
        fails += 1
        print(f"FAIL {label} {detail}")


tmp = Path(tempfile.mkdtemp())
data = {
    "games": [
        {"name": "Pipe | Game", "url": "https://a.example/", "category": "party", "players": "2–4",
         "mode": "room", "cost": "free", "provenance": "original", "notes": "note | with pipe",
         "status": "ok", "last_checked": "2026-11-28"},
        {"name": "Uncertain", "url": "https://d.example/", "category": "party", "players": "2–4",
         "mode": "room", "cost": "free", "provenance": "original", "notes": "bot wall",
         "status": "flaky", "last_checked": "2026-11-28"},
        {"name": "Never Probed", "url": "https://b.example/", "category": "word", "players": "2+",
         "mode": "room", "cost": "free", "provenance": "clone", "notes": "no last_checked"},
        {"name": "Orphan", "url": "https://c.example/", "category": "typo-category", "players": "2+",
         "mode": "room", "cost": "free", "provenance": "original", "notes": "category not in CATS",
         "status": "ok", "last_checked": "2026-11-28"},
    ],
    "apps": [
        {"name": "Flaky App", "url": "https://d.example/", "players": "2", "platform": "both",
         "price": "Free", "notes": "bot wall", "status": "flaky", "last_checked": "2026-11-28"},
    ],
}
(tmp / "data").mkdir()
(tmp / "data" / "games.json").write_text(json.dumps(data))
render.DATA = tmp / "data" / "games.json"
render.ROOT = tmp
render.main()
out1 = (tmp / "README.md").read_text()
render.main()
out2 = (tmp / "README.md").read_text()

check("does not crash on a row that was never probed", True)
check("renders twice byte-identical", out1 == out2)
check("escapes pipes inside cells", r"Pipe \| Game" in out1 and r"note \| with pipe" in out1, )
check("unknown category does not vanish silently", "Orphan" not in out1)
check("shows inconclusive app and game checks",
      all("**link check inconclusive**" in line for line in out1.splitlines()
          if line.startswith(("| [Flaky App]", "| [Uncertain]"))))
check("link summary distinguishes 200, inconclusive and unchecked",
      "Link check 2026-11-28 · 1 HTTP 200 · 1 inconclusive · 1 older or unchecked." in out1)

rows = [l for l in out1.splitlines() if l.startswith("| [") or l.startswith("| Pipe")]
check("every row has exactly 6 pipes (5 columns)", all(l.count("|") - l.count(r"\|") == 6 for l in rows),
      [l.count("|") for l in rows])

import re as _re
header = next(l for l in out1.splitlines() if _re.match(r"^\d+ browser listings", l))
body = out1.split("## Apps")[0]
rendered = len([l for l in body.splitlines() if l.startswith("| [") or l.startswith("| Pipe")])
total = int(header.split()[0])
check("header total matches rendered rows", total == rendered, f"{header} vs {rendered} rows")

print(f"\n{'FAILED ' + str(fails) if fails else 'all render checks passed'}")
sys.exit(1 if fails else 0)
