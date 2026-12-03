# 'Twas the Night

**Twelve Days of Your Code** - a Factory Automation that walks every project in the
workshop at 23:45, reads the git history like a letter from the past, and leaves a
personalised festive dispatch on the doorstep.

Every word and every number in it is mined from this machine, not written by hand:

- **1,755 commits** across **40 projects** with a history, spread over **234 days** of a life.
- **100 folders** on the workshop floor - **54** of them never committed, still unwatched.
- The **Twelve Days** verse, built from the twelve projects that got the most of you.
- The **dynasties**: `env` (8 folders), `infer` (4), `jev` (4), `cat` (3), `hack` (3).
- The **ghosts** of the workshop: projects that went quiet, with their last words intact.
- The **naughty or nice** list: real TODO debt, real uncommitted files, real projects
  with nothing pending.
- One **quest** for tonight, chosen from the data, not from a wish list.

![The Twelve Days of Your Code](out/card.png)

---

## The two automations

| # | Automation | Trigger | What it does |
|---|------------|---------|--------------|
| 1 | **'Twas the Night Sweep** | Schedule, `45 23 * * *` | Sweeps the workshop, renders the dispatch, draws the card, commits and pushes the night to this repo. |
| 2 | **Gift Wrapping (chained)** | Runs after #1 finishes | Wraps the dispatch as a GitHub issue here (and posts to Slack if a Slack connector is available). |

They are chained: the second one only starts when the first one ends, and it takes
the finished night's output as its input.

Both run on the `omarchy` computer, because that is where the workshop actually
lives - the git history, the working trees, the uncommitted files.

- Automation 1: `0858a4b2-e0fe-4150-8075-3eded41446d7`
- Automation 2: `433f54e8-a5ff-42b7-a7ba-583def9dfc6f`

Manage them in the Factory app: [app.factory.ai/automations](https://app.factory.ai/automations)

## How the sweep works

```
scripts/sweep.py    git history + working tree + TODO debt + folder census
        |           -> data/history.json   (the machine readable record)
scripts/render.py   turns the record into words and a card
        |           -> out/latest.md, out/latest.html
scripts/card.sh     headless chromium draws the card
        |           -> out/card.png
scripts/night.sh    runs the whole thing and publishes the night
scripts/publish.sh  wraps the night as an issue on this repo
```

`sweep.py` has no third party dependencies and only reads. It never writes into a
scanned project. `night.sh` is the entry point the automation calls.

### Honest numbers

Two metrics were wrong on the first pass, and both were worth fixing:

- **TODO debt** ignores `node_modules`, `.repos`, `vendor/` and lock files. Three.js
  internals are not your unfinished work. `Risk Corridor` really has **1** TODO of its
  own, not 411. `t3code` has 7, not 351.
- **Uncommitted files** ignores whitespace-only and line-ending-only diffs. `trueforge`
  showed 2,783 "changed" files that were pure CRLF churn; it actually had **zero**
  real changes and 20 TODOs to clear. The naughty list now points at real work:
  `jevception` with 103 changed files, `manomayee` with 49 changed and 124 untracked.

## Run it yourself

```bash
cd /run/media/adi/winadi/Project/guildmas/twelve-nights
bash scripts/night.sh      # sweep + render + card + publish
bash scripts/publish.sh    # wrap it as an issue
```

Point it at any other workshop with `SWEEP_ROOT=/path/to/parent bash scripts/night.sh`.

## The nights

Each night adds to this repo:

- `out/digest-YYYY-MM-DD.md` - the words, ready for Slack or an issue
- `out/card-YYYY-MM-DD.html` / `out/card-YYYY-MM-DD.png` - the card
- `data/history.json` - the full record of the workshop at that moment

Start at [the first night](out/digest-2026-12-03.md).
