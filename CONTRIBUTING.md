# Contributing

The list is one JSON file. Everything else — the README, the tables, the counts in
the header — is generated from it, so a row that is not in `data/games.json` does
not exist.

## Adding or fixing a row

Edit `data/games.json`, then run the linter:

```bash
python3 scripts/check.py     # field values, duplicates, table-breaking characters
python3 scripts/render.py    # rebuild README.md
python3 tests/test_render.py && python3 tests/test_fuzz.py
```

Then open a PR. The weekly action probes links, checks the resulting data, and
commits the result. The probe fills in `last_checked`.

### Fields

| Field | Values | Notes |
|---|---|---|
| `name` | text, 44 chars | the game, not the site, except on platform rows |
| `url` | http(s) | the thing you would send a friend |
| `category` | `word` `drawing` `deduction` `party` `board` `platform` | see below |
| `players` | `varies`, `2`, `2+`, `2–8`, `3–12+` | en dash, no spaces |
| `mode` | `room` `screen` `one-screen` `lobby` `async` | see below |
| `cost` | `free` or anything else | anything else renders a paid-tier tag |
| `provenance` | `official` `clone` `original` | |
| `notes` | text, 130 chars | what it is, in one clause; no pipes, no newlines |
| `login` | `true` | only when an account is unavoidable |

### Categories

- `word`: the answer is a word. Spelling, word-finding, clue-giving.
- `drawing`: someone draws and someone guesses.
- `deduction`: hidden roles. Someone at the table is lying about who they are.
- `party`: prompts, trivia, bluffing cards, minigame packs. Social, thin rules.
- `board`: a real ruleset and a score.
- `platform`: a catalog of separate games, usually with an account. Not one game.

A house-brand suite of party games is `party` even when it hosts fifty of them.
`platform` means the site is a storefront for other people's designs, or an engine
that runs them.

### Modes

- `room`: everyone on their own device, joined by a code or link. The default.
- `screen`: one shared display shows the game and phones are controllers, buzzers
  or private hands. Use it when the shared display is what makes the game work.
- `one-screen`: a single device, passed around or propped up.
- `lobby`: public matchmaking. You get paired with strangers.
- `async`: turn-based, moves land over days.

Optional TV support does not make a row `screen`. If the game works with everyone
on their own phone and nothing on the wall, it is `room`.

## Player counts

`players` is what the site seats. Read it off the site's own rules, lobby or FAQ
before writing it down. Where the client is a straight port and states nothing, the
publisher's count is acceptable.

`varies` is the honest answer for a catalog where the seat range depends on the
game, and for clients that never print a cap. Do not fill it in with a number you
half-remember; the column is only worth having if it is right.

## Adding a dead link

Add the URL to `dead` in `data/games.json` with a `why` and a `status` from
`dead`, `hijack`, `closed`, `flaky`, `moved`, `dupe` or `solo`. The weekly
probe saves the latest link check under `probe`. The top-level status records
the decision to exclude the site. For an existing listing, record a replacement
in its notes so readers can find another way to play.

## License

Contributions land under CC0 (see `LICENSE`). Links stay the property of whoever
runs the site they point at.
