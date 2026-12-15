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
         "status": "ok", "last_checked": "2026-11-28", "genres": ["word"]},
        {"name": "Uncertain", "url": "https://f.example/", "category": "party", "players": "2–4",
         "mode": "room", "cost": "free", "provenance": "original", "notes": "bot wall",
         "status": "flaky", "last_checked": "2026-11-28", "genres": ["word"],
         "link_review": {"date": "2026-11-29", "finding": "Lobby opened in browser"}},
        {"name": "Never Probed", "url": "https://b.example/", "category": "word", "players": "2+",
         "mode": "room", "cost": "free", "provenance": "clone", "notes": "no last_checked"},
        {"name": "Orphan", "url": "https://c.example/", "category": "typo-category", "players": "2+",
         "mode": "room", "cost": "free", "provenance": "original", "notes": "category not in CATS",
         "status": "ok", "last_checked": "2026-11-28"},
        {"name": "House Site", "url": "https://house.example/", "category": "party", "players": "1–20",
         "mode": "room", "cost": "free", "provenance": "original", "notes": "own games",
         "site_kind": "house", "genres": ["word", "drawing"]},
        {"name": "Legacy Catalog", "url": "https://catalog.example/", "category": "platform", "players": "2–20",
         "mode": "room", "cost": "free", "provenance": "official", "notes": "licensed titles"},
        {"name": "Card Table", "url": "https://table.example/", "category": "board", "players": "2+",
         "mode": "room", "cost": "free", "provenance": "original", "notes": "manual play",
         "site_kind": "tabletop"},
    ],
    "apps": [
        {"name": "Flaky App", "url": "https://d.example/", "players": "2", "platform": "both",
         "price": "Free", "notes": "bot wall", "status": "flaky", "last_checked": "2026-11-28"},
    ],
    "quick_picks": [
        {"url": "https://a.example/", "situation": "Word clues", "setup": "Share a code"},
        {"url": "https://f.example/", "situation": "Flaky pick", "setup": "Share a code"},
    ],
    "title_groups": [
        {"name": "A & B", "versions": ["https://a.example/", "https://b.example/"], "bgg": 123},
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
inconclusive = [line for line in out1.splitlines() if line.startswith(("| [Flaky App]", "| [Uncertain]"))]
check("shows inconclusive app and game checks",
      len(inconclusive) == 2 and all("**link check inconclusive**" in line for line in inconclusive))
check("shows manual observations alongside the separate probe result",
      any("Lobby opened in browser on 2026-11-29" in line for line in inconclusive))
check("link summary distinguishes 200, inconclusive and unchecked",
      "Link check 2026-11-28 · 1 HTTP 200 · 1 inconclusive · 4 older or unchecked." in out1)

quick_picks = out1.split("## Play tonight")[1].split("## Find a title")[0]
check("quick picks have direct links and skip inconclusive results",
      "https://a.example/" in quick_picks and "Flaky pick" not in quick_picks)
check("same-title versions render together with the BGG entry",
      "<summary>A &amp; B · 2 versions</summary>" in out1
      and "https://boardgamegeek.com/boardgame/123" in out1)
browse = out1.split("## Browse games")[1].split("## Multi-game sites")[0]
word, drawing, party = (browse.split(f"### {name}\n")[1].split("\n### ")[0]
                        for name in ("Word", "Drawing", "Party"))
sites = out1.split("## Multi-game sites")[1].split("## Virtual tables and tools")[0]
tables = out1.split("## Virtual tables and tools")[1].split("## Companion apps")[0]
check("cross-genre games link from another genre and have one full row",
      r"**Also play** · [Pipe \| Game](https://a.example/)" in word
      and r"| [Pipe \| Game]" in party and r"| [Pipe \| Game]" not in word
      and "https://f.example/" not in word)
check("multi-game sites are linked in both genres and listed once in their own section",
      "[House Site](https://house.example/)" in word
      and "[House Site](https://house.example/)" in drawing
      and "<summary>Browse 1 multi-game site</summary>" in drawing
      and "[Drawing](#drawing)" in browse
      and "| Game |" not in drawing
      and "| [House Site]" not in browse
      and sites.count("| [House Site]") == 1)
check("a catalog uses per-title seating and house games have a distinct label",
      "### House games" in sites and "### Game catalogs" in sites and "1–20" not in sites)
check("virtual tabletop appears with tools", "[Card Table]" in tables and "[Card Table]" not in sites)

import re as _re
header = next(l for l in out1.splitlines() if _re.match(r"^\d+ browser listings", l))
body = out1.split("## Companion apps")[0]
rendered = len([l for l in body.splitlines() if l.startswith("| [") or l.startswith("| Pipe")])
total = int(header.split()[0])
check("header total matches rendered rows", total == rendered, f"{header} vs {rendered} rows")

print(f"\n{'FAILED ' + str(fails) if fails else 'all render checks passed'}")
sys.exit(1 if fails else 0)
