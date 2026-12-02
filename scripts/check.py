#!/usr/bin/env python3
"""Lint data/games.json before probing.

Catches the failures that never announce themselves: rows that vanish from the README,
duplicates under a different URL spelling, invalid enum values, table-breaking pipes,
wrong-shaped player ranges.
"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import render  # noqa: E402

CATS = {c for c, _ in render.CATS}
GENRES = CATS - {"platform"}
MODES = set(render.MODE)
PROVS = set(render.PROV)
PLAYERS = re.compile(r"^(?:varies|\d+|\d+\+|\d+[–-]\d+\+?|—)$")
REQUIRED = ("name", "url", "category", "players", "mode", "cost", "provenance", "notes")
PROBE_STATUSES = {"ok", "dead", "hijack", "closed", "flaky", "moved"}
ARCHIVE_STATUSES = (PROBE_STATUSES - {"ok"}) | {"dupe", "solo"}
errors = []


def err(msg):
    errors.append(msg)


def norm_url(url: str) -> str:
    """Same site written two ways is still the same site."""
    u = re.sub(r"^https?://", "", str(url).lower()).rstrip("/")
    return re.sub(r"^www\.", "", u)


def main() -> int:
    data = json.loads((ROOT / "data" / "games.json").read_text())
    games = data["games"]
    seen_names, seen_urls = {}, {}

    for g in games:
        n = str(g.get("name", "<unnamed>"))[:60]
        missing = [k for k in REQUIRED if k not in g]
        if missing:
            err(f"{n}: missing {missing}")
        if g.get("category") not in CATS:
            err(f"{n}: category {g.get('category')!r} is not in render.CATS — row would disappear")
        if g.get("mode") not in MODES:
            err(f"{n}: mode {g.get('mode')!r} is not in render.MODE")
        if g.get("provenance") not in PROVS:
            err(f"{n}: provenance {g.get('provenance')!r} is not in render.PROV")
        if not re.match(r"^https?://[^\s]+\.[^\s]+$", str(g.get("url", ""))):
            err(f"{n}: bad url {g.get('url')!r}")
        if not str(g.get("notes", "")).strip():
            err(f"{n}: empty notes")
        if not PLAYERS.match(str(g.get("players", ""))):
            err(f"{n}: players {g.get('players')!r} is not 'N', 'N–M', 'N+', 'varies' or '—'")
        if str(g.get("players", "")).strip() == "1":
            err(f"{n}: single-player only, and this list is for game night")
        for field, cap in (("name", 44), ("players", 10), ("notes", 130)):
            v = str(g.get(field, ""))
            if len(v) > cap:
                err(f"{n}: {field} is {len(v)} chars, cap {cap} — table gets unreadable")
            if "|" in v or "\n" in v:
                err(f"{n}: {field} contains a pipe or newline and breaks the table")
        key = norm_url(g.get("url", ""))
        if key in seen_urls:
            err(f"{n}: same url as {seen_urls[key]}")
        seen_urls[key] = n
        if n in seen_names:
            err(f"{n}: duplicate name")
        seen_names[n] = True
        if g.get("login") not in (None, True, False):
            err(f"{n}: login must be true/false/absent")
        kind = g.get("site_kind")
        if kind is not None and (not isinstance(kind, str) or kind not in render.SITE_KINDS):
            err(f"{n}: unknown site_kind {kind!r}")
        genres = g.get("genres", [])
        if (not isinstance(genres, list)
                or any(not isinstance(genre, str) or genre not in GENRES for genre in genres)
                or len(set(genres)) != len(genres)):
            err(f"{n}: genres must be a list of distinct gameplay categories")
        elif render.site_kind(g) is None and g.get("category") in genres:
            err(f"{n}: genres lists the additional categories for a direct game")
        elif genres and isinstance(kind, str) and kind in render.TOOL_KINDS:
            err(f"{n}: genres applies to games and playable catalogs")
        review = g.get("link_review")
        if review is not None and (not isinstance(review, dict) or not review.get("finding")
                                   or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(review.get("date")))):
            err(f"{n}: link_review needs a date and finding")

    direct_urls = {g.get("url") for g in games if render.site_kind(g) is None}
    for pick in data.get("quick_picks") or []:
        if pick.get("url") not in direct_urls or not pick.get("situation") or not pick.get("setup"):
            err(f"quick pick needs a direct game URL, situation and setup: {pick}")

    for title in data.get("title_groups") or []:
        name = title.get("name")
        versions = title.get("versions")
        if not name or not isinstance(versions, list) or not versions:
            err(f"title group needs a name and at least one browser version: {title}")
            continue
        if any(not isinstance(url, str) or url not in direct_urls for url in versions):
            err(f"{name}: each version must reference a direct game URL")
        elif len(set(versions)) != len(versions):
            err(f"{name}: duplicate version URL")
        bgg = title.get("bgg")
        if bgg is not None and (type(bgg) is not int or bgg < 1):
            err(f"{name}: bgg must be a positive BoardGameGeek ID")

    PLATFORMS = {"iOS", "Android", "iOS + Android", "iOS + Android + web", "TV or browser"}
    for a in data.get("apps") or []:
        n = str(a.get("name", "<unnamed>"))
        for k in ("name", "url", "players", "platform", "price", "notes"):
            if k not in a:
                err(f"app {n}: missing {k}")
        if a.get("platform") not in PLATFORMS:
            err(f"app {n}: platform {a.get('platform')!r} is not one of {sorted(PLATFORMS)}")
        for k in ("name", "notes", "platform", "price"):
            if "|" in str(a.get(k, "")) or "\n" in str(a.get(k, "")):
                err(f"app {n}: {k} breaks the table")

    for w in data.get("sdj2026") or []:
        n = str(w.get("name", "?"))
        for k in ("name", "award", "note"):
            if not w.get(k):
                err(f"award row {n}: missing {k}")
        if w.get("where") and not str(w["where"]).startswith("http"):
            err(f"award row {n}: where is not a url")

    for x in data.get("dead") or []:
        if not x.get("url") or not x.get("why"):
            err(f"dead entry without url/why: {x}")
        if x.get("status") not in ARCHIVE_STATUSES:
            err(f"dead entry {x.get('url')}: status {x.get('status')!r} not in the ledger vocabulary")
        if "probe" in x and (not isinstance(x["probe"], dict)
                             or x["probe"].get("status") not in PROBE_STATUSES):
            err(f"dead entry {x.get('url')}: invalid probe result")
    live = {norm_url(g.get("url", "")) for g in games}
    for a in data.get("apps") or []:
        if norm_url(a.get("url", "")) in live:
            err(f"app {a['name']}: same url as a game row")

    bga = data.get("bga") or {}
    for bucket in ("free", "premium"):
        for x in bga.get(bucket) or []:
            if not x.get("name"):
                err(f"bga.{bucket}: entry without a name")
            if x.get("url") and not re.fullmatch(
                r"https://(?:[a-z0-9-]+\.)?boardgamearena\.com/gamepanel\?game=[a-z0-9]+", str(x["url"])
            ):
                err(f"bga.{bucket}: expected a direct Board Game Arena game link")

    if errors:
        print(f"{len(errors)} data problem(s):")
        for e in errors:
            print("  " + e)
        return 1
    print(f"data ok: {len(games)} games, {len(data.get('apps') or [])} apps, "
          f"{len(data.get('sdj2026') or [])} award rows")
    return 0


if __name__ == "__main__":
    sys.exit(main())
