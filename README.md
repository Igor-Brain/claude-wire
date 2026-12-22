# claude-wire

**The news desk for everything Claude.** One small Python script that watches the official Claude and Anthropic sources, finds what is genuinely new, tags it by fixed rules, and hands a clean, verified record to a dashboard. No model decides what counts as news or how it is tagged.

```
 8 official sources + 1 engineer blog ──► extract ──► dedupe ──► tag (rules) ──► verify quotes ──► run.json
 changelog · news · research · blog · Claude Code · Platform notes · status · claude.dev · borischerny.com
```

## Why it exists

Release notes, model launches, deprecations and incidents land on eight different pages. Reading them by hand is slow. Asking a model to read them is costly and can make things up. claude-wire does the reading with plain code, so the same input always gives the same output, and uses a model only for the parts that need prose.

## What it does

| Stage | What happens | Model needed? |
|---|---|---|
| Fetch | Pulls 6 pages, 6 feeds and the Anthropic sitemap | No |
| Extract | Parses entries, dates, titles and links from page, feed and embedded data, and cross-checks page against feed | No |
| Dedupe | Skips anything already logged, and skips unchanged sources by hash | No |
| Tag | Model family, model version, release signal, surface, plan, product, research area, stage | No |
| Rank | Model releases first, then changes that need action, then news. The top 8 get a story | No |
| Verify | A quote only survives if it is under 15 words and appears word for word in the page text | No |
| Summarise | Writes what changed and why it matters from the page text | Optional |

## Tagging, with receipts

Every tag carries a **basis** that says where it came from:

- `label` - printed on the official page (for example the changelog taxonomy block)
- `mentioned` - in the title, or named in a short note
- `source` - implied by the source itself (Claude Code changelog means CLI)
- `body` - the model name appears somewhere in the article text

Model tags cover **Opus, Sonnet, Haiku, Fable and Mythos**, plus a version tag when the text states one (for example `Opus 5.5`, `claude-opus-4-5`, `Mythos Preview`). Passing mentions count by design and are marked `body`, so a dashboard can filter them out. "Untagged" means no printed label and no named phrase was found. It is not a judgement of relevance.

## Principles

1. **Nothing invented.** Facts come from official pages only. Anything the script cannot confirm is left empty, not guessed.
2. **Deterministic.** Same pages in, same record out. Tags and dedupe are code, not a model's opinion.
3. **Fail loud.** A source that returns an error, an empty list or a changed layout is reported as a problem, never treated as "no news".
4. **Cheap by design.** The expensive part is a model, so the script does everything it can without one, and the model never copies data by hand.
5. **No X/Twitter.** Official sources, plus one clearly labelled exception: the personal blog of Boris Cherny, creator of Claude Code. It is his own voice, not an Anthropic announcement.

## Run it

Python 3 standard library only, no installs.

```bash
mkdir -p /tmp/work /tmp/monitor
python3 cm.py run cm-run-<newest>.json   # read the log, download, count, print what is new
# write /tmp/work/stories.json, then
python3 cm.py build my-model-name        # writes the next cm-run-*.json and a cm-budget-*.json here
```

Every run file carries a compact, checksummed log of what is already known (12-character hashes, last 10 days), so the next run needs only the newest file. Without a usable log the run stops. To look at the sources without a log: `CM_STATE_OPTIONAL=1 python3 cm.py fetch && CM_STATE_OPTIONAL=1 python3 cm.py list`.

## Fetch it safely (pinned)

Fetch a fixed commit and refuse to run anything whose checksum differs:

```bash
curl -fsSL -o cm.py https://raw.githubusercontent.com/Igor-Brain/claude-wire/<commit>/cm.py
echo "<sha256>  cm.py" | sha256sum -c --status && echo SCRIPT_OK || echo SCRIPT_FAIL
```

Current `cm.py` sha256: `6dc7710f5b2e93c169541085d6a6263dabae8ba9ee77294f439a0ed92d012d0b`

## Tests

```bash
python3 tests/test_models.py   # model-family and version tagging, plus look-alikes that must not match
python3 tests/test_golden.py   # offline run on saved pages with a frozen clock must equal tests/golden
python3 tests/test_sha.py      # the README checksum must equal the real sha256 of cm.py
python3 tests/test_state.py    # the log inside each run file: checked, merged, pruned; no usable log stops the run
python3 tests/test_reconcile.py # a page-only entry newer than the feed is feed lag, not a disagreement
python3 tests/test_source8.py   # claude.dev blog (source 8): feed listing, story page, date check, gate tolerates a prev.json without s8
python3 tests/test_source9.py   # Boris Cherny's blog (source 9): same checks
python3 tests/test_ranking.py   # duplicates, story order, 'Action needed' and product labels
```

The golden test runs the whole pipeline (`fetch`, `list`, `new`, `build`) on saved copies of the real pages in `tests/fixtures/web`, so a change to any extractor or tagging rule shows up as a reviewable diff in `tests/golden`. If a change is intended, run `python3 tests/make_golden.py` and review the diff. Pages that have no saved copy answer 404, which keeps runs deterministic.

Test seams (all off by default, behaviour is unchanged without them): `CM_HOME` moves the work folders, `CM_NOW=2026-12-05T12:00:00Z` freezes the clock, `CM_OFFLINE=1` serves pages from the fixtures instead of the network.

## Automation

- `.github/workflows/ci.yml` - runs all tests on every push and pull request.
- `.github/workflows/canary.yml` - every 6 hours it fetches the live pages and opens an issue if a source errors, returns nothing, or its layout changed, so a broken extractor is noticed before news is missed.

## Layout

- `cm.py` - the whole pipeline in one file
- `tests/` - unit tests, golden tests and saved pages
- `.github/workflows/` - CI and the layout canary
