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
MODE = {"room": "room", "one-screen": "screen", "lobby": "lobby", "async": "async"}
PROV = {"official": "official", "clone": "clone", "original": "original"}


def main() -> None:
    data = json.loads(DATA.read_text())
    games, dead = data["games"], data["dead"]
    checked = max((g.get("last_checked") or "") for g in games)
    ok = sum(1 for g in games if g.get("status") == "ok")
    n = {k: sum(1 for g in games if g["provenance"] == k) for k in ("official", "original", "clone")}

    out = [
        "# Browser game night",
        "",
        f"{ok} links, re-probed {checked}. {n['official']} official builds, {n['original']} "
        f"independent, {n['clone']} unlicensed. Free to play; four have optional paid tiers.",
        "Most are room-code games: one person opens a room, everyone else joins on their phone.",
        "",
        "`room` = own device per player · `screen` = one shared display · `lobby` = public "
        "matchmaking · `async` = turn-based · `official` = publisher build · `clone` = unlicensed "
        "copy of a published game · `original` = independent rules. Players is the range the site "
        "states; `varies` means it doesn't state one.",
        "",
    ]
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
                note = f"**{g['status']}** · " + note
            out.append(f"| {name} | {g['players']} | {MODE.get(g['mode'], g['mode'])} | "
                       f"{PROV.get(g['provenance'], g['provenance'])} | {note} |")
        out.append("")

    out += ["## Dead", "", "Still linked from older lists. Don't click.", "",
            "| URL | What happened | Use instead |", "|---|---|---|"]
    for d in dead:
        out.append(f"| `{d['url']}` | {d['why']} | {d['use']} |")
    out += ["", "## Adding", "",
            "Edit `data/games.json`, run `python3 scripts/verify.py && python3 scripts/render.py`, "
            "commit. Weekly cron re-probes everything.", ""]

    (ROOT / "README.md").write_text("\n".join(out) + "\n")
    print(f"README.md: {len(games)} games ({ok} ok), {len(dead)} dead")


if __name__ == "__main__":
    main()
