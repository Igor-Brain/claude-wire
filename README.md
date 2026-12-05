# claude-wire

**The news desk for everything Claude.** One small Python script that watches the official Claude and Anthropic sources, finds what is genuinely new, tags it by fixed rules, and hands a clean, verified record to a dashboard. No model decides what counts as news or how it is tagged.

```
 7 official sources ──► extract ──► dedupe ──► tag (rules) ──► verify quotes ──► run.json
 changelog · news · research · blog · Claude Code · Platform notes · status
```

## Why it exists

Release notes, model launches, deprecations and incidents land on seven different pages. Reading them by hand is slow. Asking a model to read them is costly and can make things up. claude-wire does the reading with plain code, so the same input always gives the same output, and uses a model only for the parts that need prose.

## What it does

| Stage | What happens | Model needed? |
|---|---|---|
| Fetch | Pulls 6 pages, 4 feeds and the Anthropic sitemap | No |
| Extract | Parses entries, dates, titles and links from page, feed and embedded data, and cross-checks page against feed | No |
| Dedupe | Skips anything already logged, and skips unchanged sources by hash | No |
| Tag | Model family, model version, release signal, surface, plan, product, research area, stage | No |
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
4. **Cheap by design.** The expensive part is a model, so the script does everything it can without one.
5. **No X/Twitter.** Official sources only.

## Run it

Python 3 standard library only, no installs.

```bash
mkdir -p /tmp/work /tmp/monitor
python3 cm.py fetch   # download sources into /tmp/monitor
python3 cm.py list    # extract entries, print per-source counts and PROBLEMS
python3 cm.py new     # find new items and tag them
python3 cm.py build my-model-name   # write /tmp/work/run.json
```

To skip items you already logged, put a tab-separated `key<TAB>title` file at `/tmp/work/logged.txt`. Story text goes in `/tmp/work/stories.json` before `build`.

## Fetch it safely (pinned)

Fetch a fixed commit and refuse to run anything whose checksum differs:

```bash
curl -fsSL -o cm.py https://raw.githubusercontent.com/Igor-Brain/claude-wire/<commit>/cm.py
echo "<sha256>  cm.py" | sha256sum -c --status && echo SCRIPT_OK || echo SCRIPT_FAIL
```

Current `cm.py` sha256: `acfa9781b8b9e1f45104649fdb1a8d0ae655de8658d7e797979e85134ec61f4e`

## Tests

```bash
python3 tests/test_models.py
```

Covers model-family and version tagging: positive cases (`Claude Opus 5.5`, `claude-3-5-sonnet-20241022`, `Mythos Preview`) and look-alikes that must not match (a sonnet by Shakespeare, a haiku about spring, `Opus 5 percent`).

## Layout

- `cm.py` - the whole pipeline in one file
- `tests/` - unit tests
