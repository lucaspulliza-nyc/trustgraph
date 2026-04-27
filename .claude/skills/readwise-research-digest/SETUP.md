# Readwise → Obsidian Research Digest — Setup Guide

## Prerequisites

1. **Readwise account** with Reader enabled
2. **Snipd** connected to Readwise (Settings → Integrations → Readwise in the Snipd app)
3. **Obsidian vault** on your filesystem
4. **Claude Code** (Pro/Max/Team/Enterprise) for scheduled routines
5. (Optional) **Anthropic API key** for AI-powered tagging

## Quick Start

### 1. Get your Readwise token

Go to [readwise.io/access_token](https://readwise.io/access_token) and copy your token.

### 2. Set environment variables

```bash
export READWISE_TOKEN="your-readwise-token-here"
export ANTHROPIC_API_KEY="your-anthropic-api-key"   # optional
export OBSIDIAN_VAULT_PATH="/path/to/your/obsidian/vault"
```

### 3. Install dependencies

```bash
pip install requests anthropic
```

### 4. Test with a dry run

```bash
cd .claude/skills/readwise-research-digest/scripts
python run_digest.py --dry-run
```

### 5. Run for real

```bash
python run_digest.py          # incremental (since last run)
python run_digest.py --full   # full sync
```

### 6. Set up the cron schedule

#### Using Claude Code Routines (recommended)

1. Go to [claude.ai/code/routines](https://claude.ai/code/routines)
2. Click **New routine**
3. Configure:
   - **Name:** Readwise Research Digest
   - **Prompt:** `/readwise-research-digest`
   - **Repository:** select this repo
   - **Environment:** create one with your `READWISE_TOKEN`, `ANTHROPIC_API_KEY`, and `OBSIDIAN_VAULT_PATH`
   - **Schedule:** Custom cron `0 11,23 * * *` (= 6 AM & 6 PM EST in UTC)
4. Click **Create**

#### Using the CLI

```
/schedule daily at 6am EST, run /readwise-research-digest
```

Then create a second schedule for 6 PM EST.

## How Engagement Classification Works

| Signal | Engaged? |
|--------|----------|
| Document in `archive` location | ✅ Yes |
| `reading_progress > 15%` | ✅ Yes |
| `first_opened_at` is not null | ✅ Yes |
| Has highlights attached | ✅ Yes |
| Has user notes | ✅ Yes |
| In `feed` or `new` with no interaction | ❌ No |

This means your RSS feeds, newsletter subscriptions, and podcast feeds
that you haven't touched are classified as "Unengaged / Inbox" — the
system processes them so you stay current without having to read
everything yourself.

## Obsidian Integration Tips

### Dataview queries

Add these to your Obsidian dashboard:

**Recent engaged articles:**
```dataview
TABLE author, companies, sectors
FROM "Research/Articles"
WHERE engaged = true
SORT file.ctime DESC
LIMIT 20
```

**All stocks mentioned this week:**
```dataview
LIST
FROM "Research/Stocks"
WHERE file.mtime >= date(today) - dur(7 days)
SORT file.name ASC
```

**Unengaged items with specific companies:**
```dataview
TABLE title, companies
FROM "Research/Articles" OR "Research/Podcasts"
WHERE engaged = false AND contains(companies, "Nvidia")
SORT file.ctime DESC
```

### Graph view

The `[[wikilinks]]` between stock files and article notes create a
natural knowledge graph in Obsidian's graph view. Filter by the
`Research/Stocks/` folder to see how companies cluster around articles.

## Architecture

```
┌─────────────────┐     ┌──────────────────┐
│  Readwise        │     │  Readwise Classic │
│  Reader API v3   │     │  API v2 (highlights)│
└────────┬────────┘     └────────┬──────────┘
         │                        │
         └──────┬─────────────────┘
                │
         ┌──────▼──────┐
         │  Merge &     │
         │  Classify    │  engaged vs unengaged
         │  Engagement  │
         └──────┬──────┘
                │
         ┌──────▼──────┐
         │  AI Tagger   │  Claude API → companies, sectors, mega-trends
         │  (+ fallback │  keyword heuristics if no API key
         │   heuristics)│
         └──────┬──────┘
                │
         ┌──────▼──────┐
         │  Obsidian    │
         │  Writer      │
         └──────┬──────┘
                │
    ┌───────────┼───────────┬──────────────┐
    ▼           ▼           ▼              ▼
 Articles/   Podcasts/   Stocks/        Digests/
 (ref notes) (ref notes) (evergreen     (daily
                          atomic files)  summary)
```
