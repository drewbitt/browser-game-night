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
# how you play: own phone per player, shared display plus phones, one shared device,
# public matchmaking, turn-based
MODE = {"room": "phones", "screen": "screen + phones", "one-screen": "1 screen",
        "lobby": "lobby", "async": "async"}
PROV = {"official": "official", "clone": "clone", "original": "original"}


def cell(v) -> str:
    """Plain table cell: no pipes, no newlines, no bracket that could close a link."""
    return (" ".join(str(v).split())
            .replace("|", "\\|").replace("[", "\\[").replace("]", "\\]"))


def link(label, url) -> str:
    """A link whose label is escaped but whose target is left intact."""
    return f"[{cell(label)}]({url})"


def main() -> None:
    data = json.loads(DATA.read_text())
    all_games = data["games"]
    known = {c for c, _ in CATS}
    games = [g for g in all_games if g["category"] in known]   # header must count what is drawn
    checked = max([g["last_checked"] for g in games if g.get("last_checked")] or [""])
    ok = sum(1 for g in games if g.get("status") in (None, "ok", "flaky", "moved"))

    unknown = sorted({g["category"] for g in all_games} - known)
    if unknown:
        print(f"warning: {len(unknown)} categor(ies) not rendered: {unknown}")
    out = ["# Browser game night", "",
           f"{len(games)} games, {ok} live, re-probed {checked}.", "",
           "Two columns carry the judgement. **Players** is the seat range the game takes on",
           "that site — stated by the site, or the publisher's count where the site follows the",
           "box and states nothing. `2+` means it stops counting at two. **How** is where the",
           "game lives while you play:", "",
           "| How | what it means |", "|---|---|",
           "| phones | everyone on their own device, private room by code or link; no shared display needed |",
           "| screen + phones | one shared display (TV, laptop, projector) shows the game, phones are controllers, buzzers or private hands |",
           "| 1 screen | one device, passed around or propped up on the table |",
           "| lobby | public matchmaking: you get paired with strangers |",
           "| async | turn-based; moves land over days, not minutes |", "",
           "**Categories** say what kind of thinking the night is:", "",
           "| Category | what belongs here |", "|---|---|",
           "| Word | the answer is a word — spelling, word-finding, clue-giving |",
           "| Drawing | someone draws, someone guesses |",
           "| Deduction | hidden roles and lies: someone at the table is not what they claim |",
           "| Party | prompts, trivia, bluffing cards, minigame suites — social, thin rules |",
           "| Cards and boards | a real game with a ruleset and a score |",
           "| Platforms | a catalog of separate games, not one game |", ""]
    for key, title in CATS:
        rows = [g for g in games if g["category"] == key]
        if not rows:
            continue
        rows.sort(key=lambda g: (g.get("status") not in (None, "ok", "moved", "flaky"), g["name"].lower()))
        head = "Site" if key == "platform" else "Game"
        out += [f"## {title}", "", f"| {head} | Players | How | Type | Notes |", "|---|---|---|---|---|"]
        for g in rows:
            name = link(g["name"], g["url"]) if g.get("status") != "dead" else cell(g["name"])
            note = g["notes"] + (" · paid tier" if g["cost"] != "free" else "")
            if g.get("login"):
                note = "needs an account · " + note
            if g.get("status") in ("dead", "hijack", "closed"):
                note = "**down** · " + note
            elif g.get("status") == "moved":
                note = f"**moved** · redirects to {g.get('redirect', '?')} · " + note
            out.append(f"| {name} | {cell(g['players'])} | {cell(MODE.get(g['mode'], g['mode']))} | "
                       f"{cell(PROV.get(g['provenance'], g['provenance']))} | {cell(note)} |")
        out.append("")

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
            where = link("Board Game Arena", s["where"]) if s["where"] else "not on Board Game Arena"
            tag = {"dead": " · **down**", "hijack": " · **down**", "closed": " · **closed**"}.get(s.get("status"), "")
            if s.get("status") == "moved":
                tag = f" · **moved** to {s.get('redirect', '?')}"
            note = s["note"] + tag
            out.append(f"| {cell(s['name'])} | {cell(s['award'])} | {where} · {cell(note)} |")
        out += ["", "Nothing else from the 2026 lists is on Board Game Arena.", ""]

    apps = data.get("apps") or []
    if apps:
        out += ["## Apps", "", "| App | Players | Platform | Price | Notes |", "|---|---|---|---|---|"]
        for a in sorted(apps, key=lambda x: (x.get("status") != "ok", x["name"].lower())):
            name = link(a["name"], a["url"]) if a.get("status") != "dead" else cell(a["name"])
            if a.get("status") in ("dead", "hijack", "closed"):
                note = "**down** · " + a["notes"]
            elif a.get("status") == "moved":
                note = f"**moved** · redirects to {a.get('redirect', '?')} · " + a["notes"]
            else:
                note = a["notes"]
            out.append(f"| {name} | {cell(a['players'])} | {cell(a['platform'])} | "
                       f"{cell(a['price'])} | {cell(note)} |")
        out.append("")

    out += ["Edit `data/games.json` and open a PR. `scripts/verify.py` re-probes every link; "
            "a weekly action commits the result.", ""]
    (ROOT / "README.md").write_text("\n".join(out) + "\n")
    print(f"README.md: {len(games)} games ({ok} ok)")


if __name__ == "__main__":
    main()
