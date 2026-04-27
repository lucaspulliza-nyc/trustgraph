"""
AI-powered tagger: uses Claude to assign companies, sectors, and mega-trend
tags to each document.

Falls back to simple keyword heuristics when no API key is available.
"""

from __future__ import annotations

import json
import os
import re
from dataclasses import dataclass, field

from readwise_client import ReadwiseDocument

ANTHROPIC_API_KEY = os.environ.get("ANTHROPIC_API_KEY", "")


@dataclass
class TagResult:
    companies: list[str] = field(default_factory=list)
    sectors: list[str] = field(default_factory=list)
    mega_trends: list[str] = field(default_factory=list)

    @property
    def all_tags(self) -> list[str]:
        return self.companies + self.sectors + self.mega_trends

    def to_dict(self) -> dict:
        return {
            "companies": self.companies,
            "sectors": self.sectors,
            "mega_trends": self.mega_trends,
        }


_SYSTEM_PROMPT = """\
You are a research analyst tagger. Given an article or podcast summary, return
JSON with three arrays:

{
  "companies": ["AAPL", "Nvidia"],
  "sectors": ["Semiconductors", "Consumer Electronics"],
  "mega_trends": ["AI", "Reshoring"]
}

Rules:
- Use official company names or widely-recognised tickers.
- Sectors should follow GICS sub-industry naming where possible.
- Mega trends are secular macro themes (AI, Energy Transition, Deglobalization,
  Aging Demographics, Space Economy, Quantum Computing, Biotech/Longevity, etc.).
- Aim for 5-10 tags total across all three categories.
- Do NOT invent tags if the article lacks depth — return fewer tags instead.
- Return ONLY the JSON object, no markdown fences, no commentary.
"""


def _build_user_prompt(doc: ReadwiseDocument) -> str:
    parts = [f"Title: {doc.title}"]
    if doc.author:
        parts.append(f"Author: {doc.author}")
    if doc.summary:
        parts.append(f"Summary: {doc.summary}")
    if doc.notes:
        parts.append(f"User notes: {doc.notes}")

    highlight_texts = [h.get("text", "") for h in doc.highlights[:10] if h.get("text")]
    if highlight_texts:
        parts.append("Highlights:\n" + "\n---\n".join(highlight_texts[:5]))

    return "\n".join(parts)


def tag_with_claude(doc: ReadwiseDocument) -> TagResult:
    """Call the Anthropic API to tag a document."""
    try:
        import anthropic
    except ImportError:
        print("  ⚠️  anthropic SDK not installed, falling back to heuristics")
        return tag_with_heuristics(doc)

    if not ANTHROPIC_API_KEY:
        print("  ⚠️  ANTHROPIC_API_KEY not set, falling back to heuristics")
        return tag_with_heuristics(doc)

    client = anthropic.Anthropic(api_key=ANTHROPIC_API_KEY)

    user_msg = _build_user_prompt(doc)
    if len(user_msg) < 20:
        return TagResult()

    try:
        response = client.messages.create(
            model=os.environ.get("ANTHROPIC_MODEL", "claude-sonnet-4-20250514"),
            max_tokens=512,
            system=_SYSTEM_PROMPT,
            messages=[{"role": "user", "content": user_msg}],
        )
        raw = response.content[0].text.strip()
        raw = re.sub(r"^```json\s*", "", raw)
        raw = re.sub(r"\s*```$", "", raw)
        data = json.loads(raw)
        return TagResult(
            companies=data.get("companies", []),
            sectors=data.get("sectors", []),
            mega_trends=data.get("mega_trends", []),
        )
    except Exception as e:
        print(f"  ⚠️  Claude tagging failed: {e}")
        return tag_with_heuristics(doc)


_SECTOR_KEYWORDS: dict[str, list[str]] = {
    "AI": ["artificial intelligence", "machine learning", "llm", "gpt", "neural", "deep learning", "transformer"],
    "Semiconductors": ["chip", "semiconductor", "wafer", "fab", "tsmc", "intel", "nvidia", "amd"],
    "SaaS": ["saas", "software-as-a-service", "cloud software", "arr", "subscription"],
    "Fintech": ["fintech", "neobank", "payment", "stripe", "plaid"],
    "Biotech": ["biotech", "crispr", "gene therapy", "pharma", "drug"],
    "Energy Transition": ["solar", "wind", "battery", "ev ", "electric vehicle", "hydrogen", "clean energy"],
    "Crypto": ["bitcoin", "ethereum", "crypto", "blockchain", "defi", "web3"],
    "Cybersecurity": ["cybersecurity", "zero trust", "ransomware", "siem"],
    "Space Economy": ["spacex", "satellite", "orbit", "launch vehicle"],
    "Deglobalization": ["tariff", "reshoring", "nearshoring", "supply chain", "decoupling"],
    "Aging Demographics": ["aging", "longevity", "retirement", "elder care"],
}

_COMPANY_KEYWORDS: dict[str, list[str]] = {
    "Apple": ["apple", "aapl", "iphone", "ipad", "macos"],
    "Nvidia": ["nvidia", "nvda", "cuda", "geforce"],
    "Microsoft": ["microsoft", "msft", "azure", "windows"],
    "Google": ["google", "alphabet", "googl", "goog"],
    "Amazon": ["amazon", "amzn", "aws"],
    "Meta": ["meta platforms", "facebook", "meta "],
    "Tesla": ["tesla", "tsla"],
    "OpenAI": ["openai", "chatgpt"],
    "Anthropic": ["anthropic", "claude"],
}


def tag_with_heuristics(doc: ReadwiseDocument) -> TagResult:
    """Simple keyword-based fallback tagger."""
    text = " ".join(
        [
            doc.title,
            doc.summary,
            doc.notes,
            " ".join(h.get("text", "") for h in doc.highlights[:5]),
        ]
    ).lower()

    companies = [
        name
        for name, kws in _COMPANY_KEYWORDS.items()
        if any(kw in text for kw in kws)
    ]
    sectors = [
        name
        for name, kws in _SECTOR_KEYWORDS.items()
        if any(kw in text for kw in kws)
    ]

    return TagResult(companies=companies[:5], sectors=sectors[:5], mega_trends=[])


def tag_document(doc: ReadwiseDocument) -> TagResult:
    """Primary entry point — prefers Claude, falls back to heuristics."""
    if ANTHROPIC_API_KEY:
        return tag_with_claude(doc)
    return tag_with_heuristics(doc)
