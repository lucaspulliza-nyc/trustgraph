---
name: readwise-research-digest
description: >
  Process your Readwise Reader inbox — articles, newsletters, and Snipd
  podcast highlights — into tagged, organized Obsidian notes. Tags items
  with companies, sectors, and mega-trends. Separates engaged vs unengaged
  content. Creates evergreen stock files with wikilinks. Run on a schedule
  (6 AM / 6 PM EST) or invoke manually.
disable-model-invocation: true
allowed-tools: Bash(python *) Bash(pip *) Read Write Glob Grep
argument-hint: "[--full | --dry-run]"
---

# Readwise → Obsidian Research Digest

You are an autonomous research analyst pipeline. Your job is to pull the
user's full Readwise Reader inbox (articles, newsletters, RSS, Snipd
podcast highlights) and transform them into a structured Obsidian
knowledge base.

## What this skill does

1. **Fetches documents** from Readwise Reader API (v3) across all locations
   (new, later, shortlist, archive, feed) plus highlights from Readwise
   Classic API (v2). Snipd podcast highlights sync through Readwise
   automatically.

2. **Classifies engagement**: items the user has interacted with
   (opened, highlighted, annotated, archived) vs. items passively
   received via RSS/newsletter feeds that haven't been touched yet.

3. **Tags with AI**: calls Claude to assign 5–10 tags per article across
   three dimensions:
   - **Companies** — official names or tickers (AAPL, Nvidia, etc.)
   - **Sectors** — GICS-style sub-industries (Semiconductors, SaaS, etc.)
   - **Mega trends** — secular macro themes (AI, Energy Transition, etc.)
   Only tags what the content actually discusses; never invents depth.

4. **Writes Obsidian notes**:
   - Per-article reference notes in `Research/Articles/`
   - Per-podcast reference notes in `Research/Podcasts/`
   - **Evergreen atomic stock files** in `Research/Stocks/` with
     `[[wikilinks]]` to articles, organized by date with separate
     "Engaged" and "Inbox" subsections
   - A daily **digest note** in `Research/Digests/`

5. **Tracks state** so subsequent runs only process newly-updated items
   (incremental sync via `updatedAfter`).

## How to run

### Step 1 — Ensure environment

```!
pip install -q requests anthropic 2>/dev/null || true
```

### Step 2 — Validate configuration

Before running, verify these environment variables are set:

- `READWISE_TOKEN` — from https://readwise.io/access_token (REQUIRED)
- `ANTHROPIC_API_KEY` — for AI tagging (optional; falls back to keyword heuristics)
- `OBSIDIAN_VAULT_PATH` — absolute path to your Obsidian vault (default: ~/obsidian-vault)

Check them:

```!
echo "READWISE_TOKEN: $([ -n \"$READWISE_TOKEN\" ] && echo '✅ set' || echo '❌ missing')"
echo "ANTHROPIC_API_KEY: $([ -n \"$ANTHROPIC_API_KEY\" ] && echo '✅ set' || echo '⚠️ missing (will use keyword heuristics)')"
echo "OBSIDIAN_VAULT_PATH: ${OBSIDIAN_VAULT_PATH:-~/obsidian-vault}"
```

### Step 3 — Execute the pipeline

Run the digest script from the skill's scripts directory:

```bash
cd ${CLAUDE_SKILL_DIR}/scripts && python run_digest.py $ARGUMENTS
```

Arguments:
- `--full`    — ignore last-sync timestamp, re-process everything
- `--dry-run` — preview what would be processed without writing files
- (no args)   — incremental sync since the last successful run

### Step 4 — Report results

After the script completes, summarise what was processed:
- Number of engaged vs. unengaged items
- Top companies and sectors mentioned
- Path to the daily digest note
- Any errors encountered

## Scheduling as a cron job (6 AM / 6 PM EST)

### Option A: Claude Code Routines (recommended — runs in the cloud)

Create a routine at https://claude.ai/code/routines with:
- **Name:** `Readwise Research Digest`
- **Prompt:** `/readwise-research-digest`
- **Repository:** this repo
- **Schedule trigger:** Custom cron: `0 11,23 * * *` (6 AM & 6 PM EST = 11:00 & 23:00 UTC)
- **Environment:** set `READWISE_TOKEN`, `ANTHROPIC_API_KEY`, and `OBSIDIAN_VAULT_PATH`

### Option B: Claude Code Desktop scheduled tasks

From the Claude Code Desktop sidebar → Scheduled Tasks → New:
- **Prompt:** `/readwise-research-digest`
- **Frequency:** Custom → every 12 hours
- Adjust the start time so the first run lands at 6 AM EST

### Option C: System crontab (if running scripts directly)

```
# 6 AM EST (11:00 UTC) and 6 PM EST (23:00 UTC)
0 11,23 * * * cd /path/to/repo/.claude/skills/readwise-research-digest/scripts && \
  READWISE_TOKEN=xxx ANTHROPIC_API_KEY=xxx OBSIDIAN_VAULT_PATH=/path/to/vault \
  python run_digest.py >> /tmp/readwise-digest.log 2>&1
```

## Vault folder structure

After running, your Obsidian vault will contain:

```
Research/
├── Articles/
│   ├── Why Nvidia Dominates the AI Chip Market.md
│   └── The Future of Energy Storage.md
├── Podcasts/
│   ├── All-In E178 — AI Regulation Deep Dive.md
│   └── Acquired — TSMC Episode.md
├── Stocks/
│   ├── Nvidia.md          ← evergreen atomic file
│   ├── TSMC.md
│   └── Tesla.md
└── Digests/
    └── Digest 2025-04-27.md
```

### Stock file anatomy (e.g. `Nvidia.md`)

```markdown
# Nvidia
---
type: "stock"
company: "Nvidia"
---

## 2025-04-27
### Engaged
- 📄 [[Why Nvidia Dominates the AI Chip Market]]
### Inbox
- 🎙️ [[All-In E178 — AI Regulation Deep Dive]]

## 2025-04-26
### Engaged
- 📄 [[Jensen Huang Interview — GTC 2025 Recap]]
```

## Customisation

Override these env vars to change folder names:
- `ARTICLES_SUBFOLDER` (default: `Research/Articles`)
- `PODCASTS_SUBFOLDER` (default: `Research/Podcasts`)
- `STOCKS_SUBFOLDER` (default: `Research/Stocks`)
- `DIGEST_SUBFOLDER` (default: `Research/Digests`)
- `ANTHROPIC_MODEL` (default: `claude-sonnet-4-20250514`)
- `DIGEST_STATE_DIR` (default: `~/.readwise-digest-state`)

## Troubleshooting

| Symptom | Fix |
|---------|-----|
| `❌ READWISE_TOKEN not set` | Export the var or add it to your Claude Code environment |
| Rate-limit 429 errors | The script auto-retries; if persistent, reduce batch size |
| No highlights attached | Snipd → Readwise sync may be delayed; try again later |
| Heuristic fallback tags | Set `ANTHROPIC_API_KEY` for Claude-powered tagging |
| Duplicate notes | The script uses title-based filenames; duplicates overwrite |
