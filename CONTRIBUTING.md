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
| `category` | `word` `drawing` `deduction` `party` `board` `platform` | primary gameplay category, or `platform` for a site or tool |
| `genres` | optional list of gameplay categories | additional genres for a game, or genres offered by a library |
| `site_kind` | `catalog` `house` `mixed` `community` `tabletop` `tool` | for multi-game sites and tools |
| `players` | `varies`, `2`, `2+`, `2–8`, `3–12+` | en dash, no spaces |
| `mode` | `room` `screen` `one-screen` `lobby` `async` | see below |
| `cost` | `free` or anything else | anything else renders a paid-tier tag |
| `provenance` | `official` `adaptation` `classic` `inspired` `original` `unknown` | game origin or rules. Library rows display `site_kind` |
| `notes` | text, 130 chars | what it is, in one clause; no pipes, no newlines |
| `login` | `true`, `false` or omitted | required, verified optional, or unrecorded. Describe host and guest differences in notes |

### Categories

- `word`: the answer is a word. Spelling, word-finding, clue-giving.
- `drawing`: someone draws and someone guesses.
- `deduction`: hidden roles. Someone at the table is lying about who they are.
- `party` covers prompts, trivia and social games.
- `board` covers tabletop, card and strategy games.
- `platform` is for libraries and tools.

Use `site_kind` when the link opens a library or tool. Use `catalog` for a library
of familiar or licensed titles, `house` for a site's own game lineup, `mixed`
for both, and `community` for games built and shared by users. Use `tabletop`
for a shared table or simulator, and `tool` for helpers such as prompt
generators. A game page on a larger site can still be a direct game entry.

Use `genres` to link a game from another category when that activity is central
to its rules. For a library, check its public game list and tag the genres
represented by playable titles. Name representative titles in `notes` when that
helps readers choose a site. Each listing has one full row, and the genre
sections link to additional relevant games and libraries.

### Quick picks and versions

`quick_picks` points to direct game URLs. Give each pick a situation and a
short setup line. Check the host and guest steps and put the main constraint
up front.

`title_groups` collects the direct URLs for the same game under a canonical
name and an optional `bgg` ID. Keep alternate versions that work especially
well or offer a useful difference such as mobile usability, private rooms,
language options, player capacity or pass-and-play. Put the difference in the
version's notes. Related games with materially different rules can have their
own entries.

Use the publisher's site, developer credits or rules to choose a provenance
label. `official` requires a publisher or licensed release. Use `adaptation`
for a version of a specific game and `inspired` for a distinct game that borrows
ideas or mechanics. `classic` covers long-established rules such as backgammon
or charades. `original` means the game originated as a browser title.
Use `unknown` when the relationship is unclear.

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

`players` is the browser version's seating. Use its rules, lobby or FAQ.
If you only have the tabletop count, label it as such in notes and leave the
browser count open.

Use `varies` when capacity depends on the game or settings, and an open range
such as `2+` if only the minimum is known. Readers pick an individual game
on a catalog site to get its own seat count.

## Adding a dead link

Add the URL to `dead` in `data/games.json` with a `why` and a `status` from
`dead`, `hijack`, `closed`, `flaky`, `moved`, `dupe` or `solo`. The weekly
probe saves the latest link check under `probe`. The top-level status records
the decision to exclude the site. For an existing listing, record a replacement
in its notes so readers can find another way to play.

When reviewing an inconclusive link, add an optional `link_review` with the
`date` and a short `finding` such as “Lobby opened in browser.” A loaded page,
a created room, and a successful guest join are different observations.

## License

Contributions land under CC0 (see `LICENSE`). Links stay the property of whoever
runs the site they point at.
