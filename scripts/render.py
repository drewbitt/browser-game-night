#!/usr/bin/env python3
"""Render README.md from data/games.json."""
import json
from collections import Counter
from html import escape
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
SITE_KINDS = {
    "catalog": "Game catalogs",
    "house": "House games",
    "mixed": "House games and adaptations",
    "community": "Community-made games",
    "tabletop": "Virtual tabletop",
    "tool": "Game tool",
}
TOOL_KINDS = {"tabletop", "tool"}
# how you play: own phone per player, shared display plus phones, one shared device,
# public matchmaking, turn-based
MODE = {"room": "room link/code", "screen": "screen + phones", "one-screen": "one device",
        "lobby": "lobby", "async": "async"}
PROV = {
    "official": "official",
    "adaptation": "adaptation",
    "clone": "adaptation",
    "classic": "classic rules",
    "inspired": "inspired",
    "original": "browser original",
    "unknown": "unconfirmed",
}
UNAVAILABLE = {"dead", "hijack", "closed"}


def cell(v) -> str:
    """Plain table cell: no pipes, no newlines, no bracket that could close a link."""
    return (" ".join(str(v).split())
            .replace("|", "\\|").replace("[", "\\[").replace("]", "\\]"))


def link(label, url) -> str:
    """A link whose label is escaped but whose target is left intact."""
    return f"[{cell(label)}]({url})"


def site_kind(row):
    """Accept existing platform rows without requiring a catalog subtype."""
    return row.get("site_kind") or ("catalog" if row.get("category") == "platform" else None)


def status_note(row) -> str:
    status = row.get("status")
    if status == "moved":
        return f"**redirects** to {row.get('redirect', 'another domain')}"
    if status == "flaky" and (review := row.get("link_review")):
        return f"**link check inconclusive** · {review['finding']} on {review['date']}"
    return {
        "dead": "**unreachable**",
        "hijack": "**possibly repurposed**",
        "closed": "**appears closed**",
        "flaky": "**link check inconclusive**",
    }.get(status, "")


def listing_link(row):
    return (cell(row["name"]) if row.get("status") in UNAVAILABLE
            else link(row["name"], row["url"]))


def listing_notes(row):
    signup = {True: "needs an account", False: "no signup"}.get(row.get("login"), "")
    return " · ".join(filter(None, (status_note(row), signup,
                                     row["notes"], "paid tier" if row["cost"] != "free" else "")))


def play_mode(row):
    return MODE.get(row["mode"], row["mode"])


def render_title_groups(titles, by_url):
    out = ["## Find a title", "",
           "Open a title to compare browser versions. Player counts and setup are per version.", ""]
    for title in titles:
        versions = [by_url[url] for url in title["versions"]]
        label = escape(title["name"])
        count = "1 version" if len(versions) == 1 else f"{len(versions)} versions"
        out += ["<details>", f"<summary>{label} · {count}</summary>", ""]
        for row in versions:
            seats = {"varies": "player count varies", "—": "player count unlisted"}.get(
                row["players"], f"{row['players']} players")
            out.append(f"- {listing_link(row)} · {cell(seats)} · {cell(play_mode(row))} "
                       f"· {cell(listing_notes(row))}")
        if title.get("bgg"):
            out += ["", f"[BoardGameGeek entry](https://boardgamegeek.com/boardgame/{title['bgg']})"]
        out += ["", "</details>", ""]
    return out


def render_browse(direct, sites):
    """Give each listing one table row and link to it from its other genres."""
    sections = []
    headings = []
    related = sorted(
        (g for g in direct if g.get("genres") and g.get("status") in (None, "ok")),
        key=lambda g: g["name"].casefold(),
    )
    catalogs = sorted(
        (g for g in sites if g.get("genres") and g.get("status") in (None, "ok")),
        key=lambda g: g["name"].casefold(),
    )
    for key, title in CATS:
        rows = [g for g in direct if g["category"] == key]
        related_links = [listing_link(g) for g in related
                         if g["category"] != key and key in g["genres"]]
        site_links = [listing_link(g) for g in catalogs if key in g["genres"]]
        if not (rows or related_links or site_links):
            continue
        headings.append(link(title, "#" + title.lower().replace(" ", "-")))
        sections += [f"### {title}", ""]
        if related_links:
            sections += ["**Also play** · " + " · ".join(related_links), ""]
        if site_links:
            label = "multi-game site" if len(site_links) == 1 else "multi-game sites"
            sections += ["<details>", f"<summary>Browse {len(site_links)} {label}</summary>", "",
                         " · ".join(site_links), "", "</details>", ""]
        if rows:
            sections += ["| Game | Players | How | Type | Notes |", "|---|---|---|---|---|"]
            for g in sorted(rows, key=lambda g: (g.get("status") in UNAVAILABLE, g["name"].lower())):
                sections.append(f"| {listing_link(g)} | {cell(g['players'])} | {cell(play_mode(g))} | "
                                f"{cell(PROV.get(g['provenance'], g['provenance']))} | {cell(listing_notes(g))} |")
            sections.append("")
    if not sections:
        return []
    return ["## Browse games", "", " · ".join(headings), ""] + sections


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
    by_url = {g["url"]: g for g in games}
    direct = [g for g in games if site_kind(g) is None]
    sites = [g for g in games if site_kind(g) is not None and site_kind(g) not in TOOL_KINDS]
    tables = [g for g in games if site_kind(g) in TOOL_KINDS]
    browse = render_browse(direct, sites)
    picks = [(p, by_url[p["url"]]) for p in (data.get("quick_picks") or [])
             if by_url[p["url"]].get("status") in (None, "ok")]
    titles = data.get("title_groups") or []
    out = ["# Browser game night", "",
           f"[![link probe](https://github.com/drewbitt/browser-game-night/actions/workflows/verify.yml/badge.svg)]"
           f"(https://github.com/drewbitt/browser-game-night/actions/workflows/verify.yml) "
           f"[![CC0](https://img.shields.io/badge/license-CC0_1.0-lightgrey.svg)](LICENSE)", "",
           f"{len(games)} browser listings for game night in the room or on a call.", ""]
    sections = [
        (picks, "Play tonight", "#play-tonight"),
        (titles, "Find a title", "#find-a-title"),
        (browse, "Browse games", "#browse-games"),
        (sites, "Multi-game sites", "#multi-game-sites"),
        (tables, "Virtual tables and tools", "#virtual-tables-and-tools"),
    ]
    out += [" · ".join(link(title, anchor) for rows, title, anchor in sections if rows), ""]
    if picks:
        out += ["## Play tonight", ""]
        out += [f"- **{cell(p['situation'])}** · {listing_link(g)} · {cell(p['setup'])}"
                for p, g in picks]
        out.append("")
    if titles:
        out += render_title_groups(titles, by_url)
    out += browse
    if sites:
        out += ['<a name="platforms"></a>', "", "## Multi-game sites", "",
                "Pick a title on the site to check seats, signup and price.", ""]
        for kind, heading in SITE_KINDS.items():
            rows = [g for g in sites if site_kind(g) == kind]
            if not rows:
                continue
            out += [f"### {heading}", "", "| Site | Common setup | Notes |", "|---|---|---|"]
            for g in sorted(rows, key=lambda g: (g.get("status") in UNAVAILABLE, g["name"].lower())):
                out.append(f"| {listing_link(g)} | {cell(play_mode(g))} | {cell(listing_notes(g))} |")
            out.append("")
        out += ["For more places to play, browse the "
                "[BoardGameGeek directory](https://boardgamegeek.com/wiki/page/on-line_games) or look up "
                "a title in [BoardGameHelpers](https://www.boardgamehelpers.com/OnlineGameCatalogue.aspx).", ""]
    if tables:
        out += ["## Virtual tables and tools", "",
                "Use these for a shared table, pieces or prompts. Rule automation varies by tool.", "",
                "| Site | Notes |", "|---|---|"]
        for g in sorted(tables, key=lambda g: (g.get("status") in UNAVAILABLE, g["name"].lower())):
            out.append(f"| {listing_link(g)} | {cell(listing_notes(g))} |")
        out.append("")

    bga = data.get("bga") or {}
    if bga:
        out += ['<a name="free-on-board-game-arena"></a>', "", "## Board Game Arena picks", "",
                "Everyone needs an account. Free members can join a Premium table started by a "
                "[Premium host](https://boardgamearena.com/faq).", ""]
        for key, label in (("free", "Free host"), ("premium", "Premium host")):
            titles = [link(g["name"], g["url"]) if g.get("url") else cell(g["name"]) for g in bga[key]]
            out.append(f"- **{label}** · " + ", ".join(titles))
        out.append("")
        if bga.get("checked_on"):
            out += [f"Host tiers checked {cell(bga['checked_on'])} against the "
                    "[Board Game Arena catalog](https://boardgamearena.com/gamelist).", ""]

    sdj = data.get("sdj2026") or []
    if sdj:
        out += ["## Spiel des Jahres 2026", "",
                "Selected titles from the [award jury](https://www.spiel-des-jahres.de/en/bestof2026/). "
                "A dash means the directory has no browser link for that title.", "",
                "| Game | Award | Browser play |", "|---|---|---|"]
        for s in sdj:
            where = "—"
            if s["where"]:
                where = ("Board Game Arena" if s.get("status") in UNAVAILABLE
                         else link("Board Game Arena", s["where"]))
            details = " · ".join(filter(None, (where, cell(s["note"]), cell(status_note(s)))))
            out.append(f"| {cell(s['name'])} | {cell(s['award'])} | {details} |")
        out.append("")

    apps = data.get("apps") or []
    if apps:
        out += ["## Companion apps", "", "Phone and tablet apps for in-person nights; the browser list above is the primary scope.", "", "| App | Players | Platform | Price | Notes |", "|---|---|---|---|---|"]
        for a in sorted(apps, key=lambda x: (x.get("status") != "ok", x["name"].lower())):
            name = cell(a["name"]) if a.get("status") in UNAVAILABLE else link(a["name"], a["url"])
            note = " · ".join(filter(None, (status_note(a), a["notes"])))
            out.append(f"| {name} | {cell(a['players'])} | {cell(a['platform'])} | "
                       f"{cell(a['price'])} | {cell(note)} |")
        out.append("")

    out += ["## Reading the tables", ""]
    if summary := probe_summary(games):
        out += [summary, "", "The weekly probe checks web responses. Dated browser notes describe "
                "what opened during manual review. The [archive](data/games.json) records excluded "
                "links and their latest probe results.", ""]
    out += ["**Players** uses the browser version's count. A plus sign gives a minimum or an open "
            "upper end. `varies` means the count depends on the title or settings.", "",
            "- **Room link/code** means everyone joins from their own device.",
            "- **Screen + phones** uses a shared display and phones as controllers.",
            "- **One device** means you pass around or share a single screen.",
            "- **Lobby** means you can find a public table or opponent.",
            "- **Async** means you can take turns on your own time.", "",
            "**Type** describes the game or its relationship to an existing title. **Official** covers "
            "publisher releases and licensed versions. **Adaptation** implements a specific game. "
            "**Classic rules** covers established games such as chess and Dots and Boxes. **Inspired** "
            "uses familiar ideas with meaningful changes. **Browser original** is a game created for "
            "the web. **Unconfirmed** means the relationship is unclear.", "",
            "## Adding a game", "",
            "See [Contributing](CONTRIBUTING.md) to add a game, a site or another way to play a title.", "",
            "The directory is licensed under [CC0](LICENSE). Linked games belong to their respective owners.", ""]
    (ROOT / "README.md").write_text("\n".join(out) + "\n")
    print(f"README.md: {len(games)} browser listings ({ok} ok)")


if __name__ == "__main__":
    main()
