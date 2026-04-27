"""
Obsidian vault writer.

Responsibilities:
1. Create / update *evergreen atomic stock files* under Research/Stocks/.
2. Write per-article or per-podcast reference notes under Research/Articles/
   or Research/Podcasts/.
3. Hyperlink ([[wikilink]]) articles into stock files, organised by date.
4. Produce a daily digest note summarising new items.
"""

from __future__ import annotations

import re
from datetime import datetime, timezone
from pathlib import Path

from config import (
    ARTICLES_FOLDER,
    DIGEST_FOLDER,
    PODCASTS_FOLDER,
    STOCKS_FOLDER,
)
from readwise_client import ReadwiseDocument
from tagger import TagResult


def _safe_filename(name: str) -> str:
    """Sanitise a string for use as a filename (no path separators, etc.)."""
    name = re.sub(r'[<>:"/\\|?*]', "", name)
    name = name.strip(". ")
    return name[:200] if name else "Untitled"


def _today_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d")


def _ensure_dir(path: Path) -> None:
    path.mkdir(parents=True, exist_ok=True)


def _frontmatter(fields: dict) -> str:
    lines = ["---"]
    for k, v in fields.items():
        if isinstance(v, list):
            lines.append(f"{k}:")
            for item in v:
                lines.append(f"  - \"{item}\"")
        elif isinstance(v, bool):
            lines.append(f"{k}: {'true' if v else 'false'}")
        else:
            val = str(v).replace('"', '\\"')
            lines.append(f'{k}: "{val}"')
    lines.append("---")
    return "\n".join(lines)


def write_article_note(doc: ReadwiseDocument, tags: TagResult) -> Path:
    """
    Create a reference note for an article or podcast.
    Returns the path to the written file.
    """
    is_podcast = doc.is_podcast
    folder = PODCASTS_FOLDER if is_podcast else ARTICLES_FOLDER
    _ensure_dir(folder)

    fname = _safe_filename(doc.title) + ".md"
    filepath = folder / fname

    fm = _frontmatter(
        {
            "title": doc.title,
            "author": doc.author,
            "source_url": doc.source_url,
            "category": "podcast" if is_podcast else doc.category,
            "published": doc.published_date or "",
            "saved": doc.saved_at[:10] if doc.saved_at else "",
            "engaged": doc.engaged,
            "companies": tags.companies,
            "sectors": tags.sectors,
            "mega_trends": tags.mega_trends,
            "site": doc.site_name,
        }
    )

    body_parts: list[str] = [fm, ""]

    stock_links = " ".join(f"[[{c}]]" for c in tags.companies)
    sector_links = " ".join(f"#sector/{s.replace(' ', '_')}" for s in tags.sectors)
    trend_links = " ".join(
        f"#trend/{t.replace(' ', '_')}" for t in tags.mega_trends
    )
    if stock_links or sector_links or trend_links:
        body_parts.append(
            f"**Tags:** {stock_links} {sector_links} {trend_links}".strip()
        )
        body_parts.append("")

    if doc.summary:
        body_parts.append("## Summary")
        body_parts.append(doc.summary)
        body_parts.append("")

    if doc.notes:
        body_parts.append("## My Notes")
        body_parts.append(doc.notes)
        body_parts.append("")

    if doc.highlights:
        body_parts.append("## Highlights")
        for h in doc.highlights:
            text = h.get("text", "")
            note = h.get("note", "")
            if text:
                body_parts.append(f"> {text}")
                if note:
                    body_parts.append(f"\n— *{note}*")
                body_parts.append("")

    if doc.source_url:
        body_parts.append(f"[Source]({doc.source_url})")

    filepath.write_text("\n".join(body_parts), encoding="utf-8")
    return filepath


def update_stock_file(
    company: str,
    article_title: str,
    article_date: str,
    is_podcast: bool,
    engaged: bool,
) -> Path:
    """
    Create or update an evergreen atomic stock file.

    Structure:
      # <Company>
      ## 2025-04-27
      ### Engaged
      - [[Article Title]]
      ### Inbox
      - [[Article Title]]
    """
    _ensure_dir(STOCKS_FOLDER)
    fname = _safe_filename(company) + ".md"
    filepath = STOCKS_FOLDER / fname

    date_header = f"## {article_date}"
    section = "Engaged" if engaged else "Inbox"
    content_type = "🎙️" if is_podcast else "📄"
    link_line = f"- {content_type} [[{article_title}]]"

    if filepath.exists():
        content = filepath.read_text(encoding="utf-8")
    else:
        content = f"# {company}\n\n"
        content += _frontmatter({"type": "stock", "company": company}) + "\n\n"

    if date_header not in content:
        content += f"\n{date_header}\n"

    subsection_header = f"### {section}"
    date_block_start = content.index(date_header)
    next_date = content.find("\n## ", date_block_start + len(date_header))
    if next_date == -1:
        next_date = len(content)

    date_block = content[date_block_start:next_date]

    if subsection_header not in date_block:
        insert_pos = date_block_start + len(date_header)
        remainder = content[insert_pos:next_date]
        if f"### {'Inbox' if engaged else 'Engaged'}" in remainder:
            if engaged:
                insert_at = date_block_start + len(date_header)
                content = (
                    content[:insert_at]
                    + f"\n{subsection_header}\n{link_line}\n"
                    + content[insert_at:]
                )
            else:
                content = (
                    content[:next_date]
                    + f"\n{subsection_header}\n{link_line}\n"
                    + content[next_date:]
                )
        else:
            content = (
                content[:date_block_start + len(date_header)]
                + f"\n{subsection_header}\n{link_line}\n"
                + content[date_block_start + len(date_header):]
            )
    else:
        sub_start = content.index(subsection_header, date_block_start)
        insert_after = sub_start + len(subsection_header)
        if link_line not in content[sub_start:next_date]:
            content = (
                content[:insert_after] + f"\n{link_line}" + content[insert_after:]
            )

    filepath.write_text(content, encoding="utf-8")
    return filepath


def write_daily_digest(
    engaged_docs: list[tuple[ReadwiseDocument, TagResult]],
    unengaged_docs: list[tuple[ReadwiseDocument, TagResult]],
) -> Path:
    """Write a daily digest note summarising all processed items."""
    _ensure_dir(DIGEST_FOLDER)
    today = _today_iso()
    filepath = DIGEST_FOLDER / f"Digest {today}.md"

    parts: list[str] = [
        _frontmatter({"date": today, "type": "digest"}),
        "",
        f"# Research Digest — {today}",
        "",
        f"**Engaged items:** {len(engaged_docs)}  ",
        f"**Inbox items:** {len(unengaged_docs)}",
        "",
    ]

    if engaged_docs:
        parts.append("## 🔍 Engaged Content")
        parts.append("")
        for doc, tags in engaged_docs:
            tag_str = ", ".join(tags.all_tags[:8])
            icon = "🎙️" if doc.is_podcast else "📄"
            parts.append(f"- {icon} [[{doc.title}]] — {tag_str}")
        parts.append("")

    if unengaged_docs:
        parts.append("## 📥 Inbox / Feed (Unengaged)")
        parts.append("")
        for doc, tags in unengaged_docs:
            tag_str = ", ".join(tags.all_tags[:8])
            icon = "🎙️" if doc.is_podcast else "📄"
            parts.append(f"- {icon} [[{doc.title}]] — {tag_str}")
        parts.append("")

    all_companies: set[str] = set()
    for _, tags in engaged_docs + unengaged_docs:
        all_companies.update(tags.companies)

    if all_companies:
        parts.append("## 🏢 Companies Mentioned")
        parts.append("")
        for c in sorted(all_companies):
            parts.append(f"- [[{c}]]")
        parts.append("")

    filepath.write_text("\n".join(parts), encoding="utf-8")
    return filepath
