# claude-wire

Script behind **The Claude Wire** dashboard: a scheduled monitor of official Claude/Anthropic sources
(changelogs, news, research, blog, Claude Code, Platform release notes, status).

- `cm.py` - fetch, extract, dedupe, tag (no model involved) and build the run file.
  Commands: `fetch`, `list`, `new`, `build <model>`.
- `tests/test_models.py` - unit tests for model-family and model-version tagging.

Tagging basis values: `label` (printed on the page), `mentioned` (title or named in text),
`source` (implied by the source), `body` (named anywhere in the article body).

Rules: nothing invented, summaries only from official article text, no X/Twitter.
