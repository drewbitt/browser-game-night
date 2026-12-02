#!/usr/bin/env python3
"""Render README.md from data/games.json."""
import json
from collections import Counter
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
# one dry line under each heading, so the sections explain themselves
BLURB = {
    "word": "The answer is a word.",
    "drawing": "Someone draws, everyone else guesses.",
    "deduction": "Someone at the table is lying.",
    "party": "Prompts, trivia, bluffing cards, minigame packs.",
    "board": "A real ruleset and a score.",
    "platform": "One account, many games.",
}
# how you play: own phone per player, shared display plus phones, one shared device,
# public matchmaking, turn-based
MODE = {"room": "phones", "screen": "screen + phones", "one-screen": "1 screen",
        "lobby": "lobby", "async": "async"}
PROV = {"official": "official", "clone": "clone", "original": "original"}
UNAVAILABLE = {"dead", "hijack", "closed"}


def cell(v) -> str:
    """Plain table cell: no pipes, no newlines, no bracket that could close a link."""
    return (" ".join(str(v).split())
            .replace("|", "\\|").replace("[", "\\[").replace("]", "\\]"))


def link(label, url) -> str:
    """A link whose label is escaped but whose target is left intact."""
    return f"[{cell(label)}]({url})"


def status_note(row) -> str:
    status = row.get("status")
    if status == "moved":
        return f"**redirects** to {row.get('redirect', 'another domain')}"
    return {
        "dead": "**unreachable**",
        "hijack": "**possibly repurposed**",
        "closed": "**appears closed**",
        "flaky": "**link check inconclusive**",
    }.get(status, "")


def probe_summary(games) -> str:
    checked = max((g["last_checked"] for g in games if g.get("last_checked")), default="")
    if not checked:
        return ""
    latest = Counter(g.get("status") for g in games if g.get("last_checked") == checked)
    counts = [
        (latest["ok"], "HTTP 200"),
        (latest["moved"], "redirected"),
        (latest["flaky"], "inconclusive"),
        (sum(latest[s] for s in UNAVAILABLE), "flagged unavailable"),
        (len(games) - sum(latest.values()), "older or unchecked"),
    ]
    return " · ".join([f"Link check {checked}"] + [f"{n} {label}" for n, label in counts if n]) + "."


def main() -> None:
    data = json.loads(DATA.read_text())
    all_games = data["games"]
    known = {c for c, _ in CATS}
    games = [g for g in all_games if g["category"] in known]   # header must count what is drawn
    ok = sum(g.get("status") == "ok" for g in games)

    unknown = sorted({g["category"] for g in all_games} - known)
    if unknown:
        print(f"warning: {len(unknown)} categor(ies) not rendered: {unknown}")
    out = ["# Browser game night", "",
           f"[![link probe](https://github.com/drewbitt/browser-game-night/actions/workflows/verify.yml/badge.svg)]"
           f"(https://github.com/drewbitt/browser-game-night/actions/workflows/verify.yml) "
           f"[![CC0](https://img.shields.io/badge/license-CC0_1.0-lightgrey.svg)](LICENSE)", "",
           f"{len(games)} browser listings for game night in the room or on a call.", ""]
    for key, title in CATS:
        rows = [g for g in games if g["category"] == key]
        if not rows:
            continue
        rows.sort(key=lambda g: (g.get("status") in UNAVAILABLE, g["name"].lower()))
        head = "Site" if key == "platform" else "Game"
        out += [f"## {title}", "", f"*{BLURB[key]}*", "",
                f"| {head} | Players | How | Type | Notes |", "|---|---|---|---|---|"]
        for g in rows:
            name = cell(g["name"]) if g.get("status") in UNAVAILABLE else link(g["name"], g["url"])
            note = " · ".join(filter(None, (status_note(g), "needs an account" if g.get("login") else "",
                                            g["notes"], "paid tier" if g["cost"] != "free" else "")))
            out.append(f"| {name} | {cell(g['players'])} | {cell(MODE.get(g['mode'], g['mode']))} | "
                       f"{cell(PROV.get(g['provenance'], g['provenance']))} | {cell(note)} |")
        out.append("")

    bga = data.get("bga") or {}
    if bga:
        out += ["## Free on Board Game Arena", "",
                "An account gets you these without paying: "
                + ", ".join(x["name"] for x in bga["free"]) + ".", "",
                "These sit behind Premium: " + ", ".join(x["name"] for x in bga["premium"]) + ".", ""]

    sdj = data.get("sdj2026") or []
    if sdj:
        out += ["## Spiel des Jahres 2026", "",
                "| Game | Award | Play it |", "|---|---|---|"]
        for s in sdj:
            where = "Box only"
            if s["where"]:
                where = ("Board Game Arena" if s.get("status") in UNAVAILABLE
                         else link("Board Game Arena", s["where"]))
            details = " · ".join(filter(None, (where, cell(s["note"]), cell(status_note(s)))))
            out.append(f"| {cell(s['name'])} | {cell(s['award'])} | {details} |")
        out.append("")

    apps = data.get("apps") or []
    if apps:
        out += ["## Apps", "", "| App | Players | Platform | Price | Notes |", "|---|---|---|---|---|"]
        for a in sorted(apps, key=lambda x: (x.get("status") != "ok", x["name"].lower())):
            name = cell(a["name"]) if a.get("status") in UNAVAILABLE else link(a["name"], a["url"])
            note = " · ".join(filter(None, (status_note(a), a["notes"])))
            out.append(f"| {name} | {cell(a['players'])} | {cell(a['platform'])} | "
                       f"{cell(a['price'])} | {cell(note)} |")
        out.append("")

    out += ["## Reading the tables", ""]
    if summary := probe_summary(games):
        out += [summary, "", "The weekly probe checks web responses. Playing a game requires a "
                "separate room check. The [archive](data/games.json) records excluded links and "
                "their latest probe results.", ""]
    out += ["`Players` is what the site seats, not what the box promises. `2+` means the site "
            "stops counting at two, and `varies` means it depends which game in the catalog you "
            "pick.", "",
            "`How` is where the game lives while you play:", "",
            "- **phones**: everyone on their own device, joined by a code or a link.",
            "- **screen + phones**: one shared screen shows the game, phones are controllers, "
            "buzzers or private hands.",
            "- **1 screen**: a single device, passed around or propped up on the table.",
            "- **lobby**: public matchmaking, so you get paired with strangers.",
            "- **async**: turn-based, with moves landing over days.", "",
            "`Type` is where the build came from. **official** is the publisher's own, **clone** "
            "reimplements someone else's design, and **original** was made for that one site.", "",
            "## Adding a game", "",
            "Edit `data/games.json` and run `python3 scripts/check.py` before opening a PR. The "
            "linter catches the failures that stay quiet: rows that never reach the README, one "
            "site written two ways, a pipe that breaks the table, a player count no page states. "
            "`CONTRIBUTING.md` lists the fields.", "",
            "The list is CC0. The games are not: every link belongs to whoever runs it.", ""]
    (ROOT / "README.md").write_text("\n".join(out) + "\n")
    print(f"README.md: {len(games)} browser listings ({ok} ok)")


if __name__ == "__main__":
    main()
