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
    ok = sum(1 for g in games if g.get("status") in (None, "ok", "flaky"))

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
            if g.get("login"):
                note = "needs an account · " + note
            if g.get("status") in ("dead", "hijack"):
                note = "**down** · " + note
            out.append(f"| {name} | {g['players']} | {MODE.get(g['mode'], g['mode'])} | "
                       f"{PROV.get(g['provenance'], g['provenance'])} | {note} |")
        out.append("")

    out += ["Edit `data/games.json` and open a PR. `scripts/verify.py` re-probes every link; "
            "a weekly action commits the result.", ""]

    bga = data.get("bga") or {}
    if bga:
        out += ["## Free on Board Game Arena", "",
                "Licensed tables anyone with a free account can open — no Premium:", ""]
        out.append(", ".join(f"{x['name']}" for x in bga["free"]) + ".")
        out += ["", "Premium-only tables of the same kind: "
                + ", ".join(x["name"] for x in bga["premium"]) + ".", "",
                "BGA always needs an account. The cards-and-boards rows above cover most of "
                "these without one.", ""]

    sdj = data.get("sdj2026") or []
    if sdj:
        out += ["## Spiel des Jahres 2026", "", "| Game | Award | Digital |", "|---|---|---|"]
        for s in sdj:
            where = f"[Board Game Arena]({s['where']})" if s["where"] else "not on Board Game Arena"
            out.append(f"| {s['name']} | {s['award']} | {where} · {s['note']} |")
        out += ["", "Nothing else from the 2026 lists is on Board Game Arena.", ""]

    apps = data.get("apps") or []
    if apps:
        out += ["## Apps", "", "| App | Players | Platform | Price | Notes |", "|---|---|---|---|---|"]
        for a in sorted(apps, key=lambda x: (x.get("status") != "ok", x["name"].lower())):
            name = f"[{a['name']}]({a['url']})" if a.get("status") != "dead" else a["name"]
            note = a["notes"] if a.get("status") in (None, "ok") else "**down** · " + a["notes"]
            out.append(f"| {name} | {a['players']} | {a['platform']} | {a['price']} | {note} |")
        out.append("")

    (ROOT / "README.md").write_text("\n".join(out) + "\n")
    print(f"README.md: {len(games)} games ({ok} ok)")


if __name__ == "__main__":
    main()
