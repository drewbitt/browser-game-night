#!/usr/bin/env python3
"""Render README.md from data/games.json."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data" / "games.json"

CATS = [
    ("word", "Word"),
    ("drawing", "Drawing"),
    ("deduction", "Deduction"),
    ("party", "Party"),
    ("board", "Cards and boards"),
    ("platform", "Platforms"),
]
# how you play: own phone per player, one shared screen, public matchmaking, turn-based
MODE = {"room": "phones", "one-screen": "1 screen", "lobby": "lobby", "async": "async"}
PROV = {"official": "official", "clone": "clone", "original": "original"}


def main() -> None:
    data = json.loads(DATA.read_text())
    games = data["games"]
    checked = max((g.get("last_checked") or "") for g in games)
    ok = sum(1 for g in games if g.get("status") == "ok")

    out = ["# Browser game night", "", f"{ok} links, re-probed {checked}.", ""]
    for key, title in CATS:
        rows = [g for g in games if g["category"] == key]
        if not rows:
            continue
        rows.sort(key=lambda g: (g.get("status") != "ok", g["name"].lower()))
        out += [f"## {title}", "", "| Game | Players | How | Type | Notes |", "|---|---|---|---|---|"]
        for g in rows:
            name = f"[{g['name']}]({g['url']})" if g.get("status") != "dead" else g["name"]
            note = g["notes"] + (" · paid tier" if g["cost"] != "free" else "")
            if g.get("status") not in (None, "ok"):
                note = f"**down** · " + note
            out.append(f"| {name} | {g['players']} | {MODE.get(g['mode'], g['mode'])} | "
                       f"{PROV.get(g['provenance'], g['provenance'])} | {note} |")
        out.append("")

    out += ["Edit `data/games.json` and open a PR. `scripts/verify.py` re-probes every link; "
            "a weekly action commits the result.", ""]

    (ROOT / "README.md").write_text("\n".join(out) + "\n")
    print(f"README.md: {len(games)} games ({ok} ok)")


if __name__ == "__main__":
    main()
