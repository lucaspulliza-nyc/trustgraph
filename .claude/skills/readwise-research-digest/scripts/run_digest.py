#!/usr/bin/env python3
"""
Main orchestrator for the Readwise → Obsidian research digest pipeline.

Usage:
    python run_digest.py              # incremental sync (since last run)
    python run_digest.py --full       # full sync (all documents)
    python run_digest.py --dry-run    # preview without writing files

Exit codes:
    0  success
    1  missing configuration
    2  API error
"""

from __future__ import annotations

import argparse
import sys
import time
from datetime import datetime, timezone

from config import READWISE_TOKEN, OBSIDIAN_VAULT_PATH


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Readwise → Obsidian research digest pipeline"
    )
    parser.add_argument(
        "--full", action="store_true", help="Full sync (ignore last-sync state)"
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Preview what would be processed without writing files",
    )
    args = parser.parse_args()

    if not READWISE_TOKEN:
        print("❌ READWISE_TOKEN environment variable is not set.")
        print("   Get your token from https://readwise.io/access_token")
        return 1

    from state import load_last_sync, save_last_sync
    from readwise_client import (
        fetch_reader_documents,
        fetch_highlights_for_books,
        merge_highlights_into_documents,
    )
    from tagger import tag_document, TagResult
    from obsidian_writer import (
        write_article_note,
        update_stock_file,
        write_daily_digest,
    )

    run_start = datetime.now(timezone.utc).isoformat()

    updated_after = None if args.full else load_last_sync()
    if updated_after:
        print(f"📅 Incremental sync — fetching items updated after {updated_after}")
    else:
        print("📅 Full sync — fetching all items")

    print("\n🔄 Fetching Reader documents …")
    docs = fetch_reader_documents(updated_after=updated_after)
    print(f"   Found {len(docs)} document(s)")

    print("🔄 Fetching Readwise highlights …")
    hl_books = fetch_highlights_for_books(updated_after=updated_after)
    print(f"   Found highlights from {len(hl_books)} book(s)")

    merge_highlights_into_documents(docs, hl_books)

    engaged: list[tuple] = []
    unengaged: list[tuple] = []

    total = len(docs)
    for i, doc in enumerate(docs, 1):
        print(f"\n[{i}/{total}] {doc.title[:80]}")
        print(f"   Category: {doc.category} | Location: {doc.location} | "
              f"Progress: {doc.reading_progress:.0%} | "
              f"Highlights: {len(doc.highlights)}")

        engagement = "✅ Engaged" if doc.engaged else "📥 Unengaged"
        print(f"   Engagement: {engagement}")

        tags = tag_document(doc)
        print(f"   Tags: {', '.join(tags.all_tags) or '(none)'}")

        if args.dry_run:
            print("   (dry-run — skipping file writes)")
            if doc.engaged:
                engaged.append((doc, tags))
            else:
                unengaged.append((doc, tags))
            continue

        note_path = write_article_note(doc, tags)
        print(f"   📝 Wrote note: {note_path.name}")

        article_date = doc.published_date or doc.saved_at[:10] if doc.saved_at else datetime.now(timezone.utc).strftime("%Y-%m-%d")
        for company in tags.companies:
            stock_path = update_stock_file(
                company=company,
                article_title=doc.title,
                article_date=article_date,
                is_podcast=doc.is_podcast,
                engaged=doc.engaged,
            )
            print(f"   📊 Updated stock file: {stock_path.name}")

        if doc.engaged:
            engaged.append((doc, tags))
        else:
            unengaged.append((doc, tags))

        time.sleep(0.3)

    if not args.dry_run and (engaged or unengaged):
        digest_path = write_daily_digest(engaged, unengaged)
        print(f"\n📋 Daily digest: {digest_path}")

    if not args.dry_run:
        save_last_sync(run_start)
        print("💾 Sync state saved")

    print(f"\n✅ Done! Processed {len(engaged)} engaged + "
          f"{len(unengaged)} unengaged items")
    print(f"   Vault: {OBSIDIAN_VAULT_PATH}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
