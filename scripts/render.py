#!/usr/bin/env python3
"""Render README.md from data/games.json."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data" / "games.json"

CATS = [
    ("word", "Word and clue-giving", "Co-op clues, word races, categories."),
    ("drawing", "Drawing and telephone", "Sketch, guess, pass it on."),
    ("deduction", "Deduction and bluffing", "Hidden roles, spies, lying."),
    ("party", "Light party and libraries", "Room-code libraries, press-your-luck, quiz."),
    ("board", "Cards and light boards", "Classic card games and board clones."),
    ("platform", "Platforms", "Many games, one account."),
]
MODE = {"room": "room code", "one-screen": "one screen", "lobby": "public lobby", "async": "async"}
COST = {"free": "free", "free+paid": "free + paid tier", "paid": "paid"}
PROV = {"official": "official", "fan": "fan", "clone": "unlicensed clone"}


def esc(s: str) -> str:
    return s.replace("|", "\\|")


def main() -> None:
    data = json.loads(DATA.read_text())
    games, dead = data["games"], data["dead"]
    checked = max((g.get("last_checked") or "") for g in games)
    ok = sum(1 for g in games if g.get("status") == "ok")
    out = [
        "# Online board and party games",
        "",
        f"**{len(games)} live entries · {ok} verified reachable · {len(dead)} dead links documented.** "
        f"Last probe: {checked}.",
        "",
        "A list of games you can actually open tonight. Every row carries its play shape "
        "(room code on your own phone vs one shared screen), cost, and whether it is the "
        "publishers' build or a fan reimplementation. Links are re-probed weekly by "
        "`scripts/verify.py`; rows that stop resolving move to [Dead links](#dead-links).",
        "",
        "## How to read this",
        "",
        "| Column | Meaning |",
        "|---|---|",
        "| Mode | `room code` = each player on their own device; `one screen` = share a display; "
        "`public lobby` = matchmaking; `async` = turn-based |",
        "| Type | `official` = publisher-licensed; `fan` = unofficial but original; "
        "`unlicensed clone` = commercial game reimplemented with new art |",
        "| Checked | HTTP status from the last probe. `flaky` is not dead |",
        "",
        "## Play tonight",
        "",
        "Four that work without an account, in the order I would reach for them:",
        "",
        "1. **[Table Party](https://tableparty.io/)** — 51 games on one room code, phones only, no ads.",
        "2. **[Gartic Phone](https://garticphone.com/)** — drawing telephone; the fastest laugh in the genre.",
        "3. **[Codenames](https://codenames.game/)** — official build, room URL, 4+ players.",
        "4. **[Board Game Arena](https://boardgamearena.com/)** — when the group wants a real board game",
        "   and has 20 minutes for the tutorial.",
        "",
    ]
    for key, title, blurb in CATS:
        rows = [g for g in games if g["category"] == key]
        if not rows:
            continue
        rows.sort(key=lambda g: (g.get("status") != "ok", g["name"].lower()))
        out += [f"## {title}", "", blurb, "",
                "| Game | Players | Mode | Cost | Type | Checked | Notes |",
                "|---|---|---|---|---|---|---|"]
        for g in rows:
            link = f"[{esc(g['name'])}]({g['url']})" if g.get("status") != "dead" else esc(g["name"])
            check = "ok" if g.get("status") == "ok" else f"**{g.get('status')}** ({g.get('http')})"
            out.append(
                f"| {link} | {g['players']} | {MODE.get(g['mode'], g['mode'])} | "
                f"{COST.get(g['cost'], g['cost'])} | {PROV.get(g['provenance'], g['provenance'])} | "
                f"{check} | {esc(g['notes'])} |")
        out.append("")
    out += ["## Dead links", "",
            "Kept deliberately: these appear in older lists and still get clicked. "
            "Do not resurrect a row without probing it first.", "",
            "| URL | Status | Use instead |", "|---|---|---|"]
    for d in dead:
        out.append(f"| `{d['url']}` | {esc(d['why'])} | {esc(d['use'])} |")
    out += ["", "## Contributing", "",
            "Add an entry to `data/games.json`, run `python3 scripts/verify.py`, then "
            "`python3 scripts/render.py`. A row without a working URL and a stated play "
            "shape is not merged — the point of this list is that it is checked.", ""]
    (ROOT / "README.md").write_text("\n".join(out) + "\n")
    print(f"README.md written: {len(games)} games, {len(dead)} dead")


if __name__ == "__main__":
    main()
