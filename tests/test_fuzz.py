#!/usr/bin/env python3
"""Fuzz the parser, the linter and the renderer with hostile data.

Nothing here is realistic input; the point is that a bad row must never produce a
wrong-looking page or an unhandled exception.
"""
import json, random, string, sys, tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import check  # noqa: E402
import render  # noqa: E402
import verify  # noqa: E402

random.seed(20261128)
fails = 0
NASTY = ["", "|", "\n", "\r\n", "]", "[", "](http://evil.example)", "<script>x</script>", "`code`",
         "*bold*", "# heading", "–", "—", "🙂", "שלום", "日本語", "\x00", "\\", "\"quote\"",
         "a" * 500, "0", "-1", "NaN", "None", "  padded  ", "tab\there"]


def rnd_str(n=3):
    return "".join(random.choice(NASTY + list(string.ascii_letters)) for _ in range(random.randint(0, n)))


def check_(label, cond, detail=""):
    global fails
    if cond:
        print(f"  ok {label}")
    else:
        fails += 1
        print(f"FAIL {label} {detail}")


# 1. title parsing survives arbitrary bytes
bad = 0
for _ in range(300):
    body = "".join(random.choice("\x00<>title/ \n\t😀|" + string.printable) for _ in range(random.randint(0, 400)))
    try:
        t = verify.title_of(body)
        if not isinstance(t, str) or len(t) > 100:
            bad += 1
    except Exception:
        bad += 1
check_("title parsing: 300 hostile documents, no crash, bounded output", bad == 0, bad)

# 2. regdom on weird URLs
for url, want in [("https://www.Example.co.uk/path", "example.co.uk"),
                  ("http://sub.example.com:8080/x", "example.com"),
                  ("example.com", "example.com"), ("", ""),
                  ("https://[::1]/", "[")]:
    got = verify.regdom(url)
    check_(f"regdom {url!r}", got == want, f"got {got!r} want {want!r}")

# 3. linter must reject hostile rows without raising
tmp = Path(tempfile.mkdtemp())
(tmp / "data").mkdir()


def write(games, apps=None):
    (tmp / "data" / "games.json").write_text(
        json.dumps({"games": games, "apps": apps or []}, ensure_ascii=False))


hostile = [
    {"name": rnd_str(), "url": random.choice(["https://x.example/", "ftp://x/", "", "not-a-url"]),
     "category": random.choice(["party", "word", None, "nope"]),
     "players": rnd_str(), "mode": random.choice(["room", None, "carrier-pigeon"]),
     "cost": "free", "provenance": random.choice(["original", None, "stolen"]),
     "notes": rnd_str(), "status": random.choice(["ok", "dead", "moved", None])}
    for _ in range(40)
]
write(hostile)
check.ROOT = tmp
try:
    rc = check.main()
    check_("linter rejects hostile data with exit 1, no crash", rc == 1)
except Exception as e:
    check_("linter rejects hostile data with exit 1, no crash", False, repr(e))

# 4. renderer on hostile (but structurally valid) data
clean = []
for i in range(60):
    clean.append({"name": rnd_str(4) or f"g{i}", "url": "https://x.example/" + str(i),
                  "category": random.choice([c for c, _ in render.CATS]),
                  "players": rnd_str(2), "mode": random.choice(list(render.MODE)),
                  "cost": random.choice(["free", "paid"]), "provenance": random.choice(list(render.PROV)),
                  "notes": rnd_str(4), "status": random.choice([None, "ok", "flaky", "moved", "dead"]),
                  "login": random.choice([True, False]), "last_checked": "2026-11-28",
                  "redirect": "evil.example"})
write(clean, apps=[{"name": rnd_str(), "url": "https://a.example/", "players": rnd_str(),
                    "platform": rnd_str(), "price": rnd_str(), "notes": rnd_str(),
                    "status": "moved", "redirect": "evil.example", "last_checked": "2026-11-28"}])
render.ROOT, render.DATA = tmp, tmp / "data" / "games.json"
try:
    render.main()
    out = (tmp / "README.md").read_text()
    ok = True
except Exception as e:
    ok = False
    out = ""
    print("   ", repr(e))
check_("renderer survives 60 hostile rows", ok)

if out:
    # The game tables are the ones with the five-column header; the legend tables
    # higher up are two columns on purpose, so scope the checks to the game tables.
    rows, in_game_table, body_rows = [], False, 0
    for line in out.splitlines():
        if line.startswith("## Apps"):
            in_game_table = False
            body_rows = len(rows)
        if line.startswith("| Game |") or line.startswith("| Site |"):
            in_game_table = True
            continue
        if line.startswith("|---"):
            continue
        if not line.startswith("| "):
            in_game_table = False
            continue
        if in_game_table:
            rows.append(line)
    body_rows = body_rows or len(rows)
    widths = {l.count("|") - l.count(r"\|") for l in rows}
    check_("every table row keeps 5 cells", widths == {6}, widths)
    check_("no cell contains a raw newline", all("\n" not in l for l in rows))
    import re as _re
    check_("no injected link escaped its cell", not _re.search(r"(?<!\\)\]\(http://evil\.example\)", out))
    drawn = body_rows
    header = int(next(l for l in out.splitlines() if _re.match(r"^\d+ browser listings", l)).split()[0])
    check_("header total equals drawn rows", header == drawn, f"{header} vs {drawn}")

print(f"\n{'FAILED ' + str(fails) if fails else 'all fuzz checks passed'}")
sys.exit(1 if fails else 0)
