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


def cell(v) -> str:
    """Table cells must not contain pipes or newlines."""
    return " ".join(str(v).split()).replace("|", "\\|")


def main() -> None:
    data = json.loads(DATA.read_text())
    all_games = data["games"]
    known = {c for c, _ in CATS}
    games = [g for g in all_games if g["category"] in known]   # header must count what is drawn
    checked = max([g["last_checked"] for g in games if g.get("last_checked")] or [""])
    ok = sum(1 for g in games if g.get("status") in (None, "ok", "flaky"))

    unknown = sorted({g["category"] for g in all_games} - known)
    if unknown:
        print(f"warning: {len(unknown)} categor(ies) not rendered: {unknown}")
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
            out.append(f"| {cell(name)} | {cell(g['players'])} | {cell(MODE.get(g['mode'], g['mode']))} | "
                       f"{cell(PROV.get(g['provenance'], g['provenance']))} | {cell(note)} |")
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
            note = s["note"] + (" · **down**" if s.get("status") in ("dead", "hijack") else "")
            out.append(f"| {cell(s['name'])} | {cell(s['award'])} | {cell(where)} · {cell(note)} |")
        out += ["", "Nothing else from the 2026 lists is on Board Game Arena.", ""]

    apps = data.get("apps") or []
    if apps:
        out += ["## Apps", "", "| App | Players | Platform | Price | Notes |", "|---|---|---|---|---|"]
        for a in sorted(apps, key=lambda x: (x.get("status") != "ok", x["name"].lower())):
            name = f"[{a['name']}]({a['url']})" if a.get("status") != "dead" else a["name"]
            note = a["notes"] if a.get("status") in (None, "ok", "flaky") else "**down** · " + a["notes"]
            out.append(f"| {cell(name)} | {cell(a['players'])} | {cell(a['platform'])} | "
                       f"{cell(a['price'])} | {cell(note)} |")
        out.append("")

    (ROOT / "README.md").write_text("\n".join(out) + "\n")
    print(f"README.md: {len(games)} games ({ok} ok)")


if __name__ == "__main__":
    main()
