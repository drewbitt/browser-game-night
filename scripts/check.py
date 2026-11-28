#!/usr/bin/env python3
"""Lint data/games.json before probing. Catches the failures that don't announce themselves:
rows that vanish from the README, duplicate entries, invalid enum values, unescaped table pipes."""
import json, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import render  # noqa: E402

CATS = {c for c, _ in render.CATS}
MODES = set(render.MODE)
PROVS = set(render.PROV)
errors = []


def err(msg):
    errors.append(msg)


def main() -> int:
    data = json.loads((ROOT / "data" / "games.json").read_text())
    games = data["games"]
    seen_names, seen_urls = {}, {}

    for g in games:
        n = g.get("name", "<unnamed>")
        if g.get("category") not in CATS:
            err(f"{n}: category {g.get('category')!r} is not in render.CATS — row would disappear")
        if g.get("mode") not in MODES:
            err(f"{n}: mode {g.get('mode')!r} is not in render.MODE")
        if g.get("provenance") not in PROVS:
            err(f"{n}: provenance {g.get('provenance')!r} is not in render.PROV")
        if not g.get("url", "").startswith(("http://", "https://")):
            err(f"{n}: bad url {g.get('url')!r}")
        if not g.get("notes"):
            err(f"{n}: empty notes")
        for field in ("name", "players", "notes"):
            if "|" in str(g.get(field, "")):
                err(f"{n}: pipe in {field} breaks the markdown table")
        key = g.get("url", "").rstrip("/").lower()
        if key in seen_urls:
            err(f"{n}: same url as {seen_urls[key]}")
        seen_urls[key] = n
        if n in seen_names:
            err(f"{n}: duplicate name")
        seen_names[n] = True

    for a in data.get("apps") or []:
        if "|" in a.get("notes", "") or "|" in a.get("name", ""):
            err(f"app {a.get('name')}: pipe breaks the table")

    if errors:
        print(f"{len(errors)} data problem(s):")
        for e in errors:
            print("  " + e)
        return 1
    print(f"data ok: {len(games)} games, {len(data.get('apps') or [])} apps")
    return 0


if __name__ == "__main__":
    sys.exit(main())
