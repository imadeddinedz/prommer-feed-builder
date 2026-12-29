#!/usr/bin/env python3
"""Build a valid RSS 2.0 feed for prommer.net from its live sitemap-0.xml
and flag factual drift between /llms.txt and indexed sitemap URLs.
Zero external dependencies (stdlib only).
"""

from __future__ import annotations

import json
import re
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from email.utils import format_datetime
from pathlib import Path

SITE = "https://prommer.net"
SITEMAP_URL = f"{SITE}/sitemap-0.xml"
LLMS_URL = f"{SITE}/llms.txt"
OUT_DIR = Path(__file__).resolve().parent


def fetch_text(url: str, timeout: int = 15) -> str:
    req = urllib.request.Request(url, headers={"User-Agent": "prommer-feed-builder/1.0"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read().decode("utf-8", "ignore")


def extract_locs(sitemap_xml: str) -> list[str]:
    return re.findall(r"<loc>(.*?)</loc>", sitemap_xml)


def slug_to_title(url: str) -> str:
    slug = url.rstrip("/").split("/")[-1]
    acronyms = {"ai": "AI", "cto": "CTO", "cio": "CIO", "ceo": "CEO", "roi": "ROI"}
    words = [acronyms.get(w.lower(), w.capitalize()) for w in slug.split("-") if w]
    return " ".join(words) or url


def filter_tech_articles(urls: list[str]) -> list[str]:
    skip_suffixes = ("/en/tech/", "/en/tech/guides/", "/en/tech/profile/")
    out = []
    for u in urls:
        if "/en/tech/" not in u:
            continue
        if any(u.endswith(s) for s in skip_suffixes):
            continue
        out.append(u)
    return sorted(set(out))


def build_rss(urls: list[str], built_at: datetime | None = None) -> str:
    now = built_at or datetime.now(timezone.utc)
    rss = ET.Element("rss", {"version": "2.0", "xmlns:atom": "http://www.w3.org/2005/Atom"})
    ch = ET.SubElement(rss, "channel")
    ET.SubElement(ch, "title").text = "Thomas Prommer - Tech & AI"
    ET.SubElement(ch, "link").text = f"{SITE}/en/tech/"
    ET.SubElement(ch, "description").text = (
        "Essays on AI-native operations, agentic engineering, and tech leadership from prommer.net."
    )
    ET.SubElement(ch, "language").text = "en"
    ET.SubElement(ch, "lastBuildDate").text = format_datetime(now)
    ET.SubElement(
        ch,
        "atom:link",
        {"href": f"{SITE}/rss.xml", "rel": "self", "type": "application/rss+xml"},
    )

    for u in urls:
        item = ET.SubElement(ch, "item")
        ET.SubElement(item, "title").text = slug_to_title(u)
        ET.SubElement(item, "link").text = u
        ET.SubElement(item, "guid", {"isPermaLink": "true"}).text = u
        ET.SubElement(item, "category").text = "Tech & AI"

    ET.indent(rss, space="  ")
    return '<?xml version="1.0" encoding="UTF-8"?>\n' + ET.tostring(rss, encoding="unicode") + "\n"


def parse_llms_claims(llms_text: str) -> dict[str, int | None]:
    tech_m = re.search(r"~?(\d+)\s+English pages", llms_text)
    train_m = re.search(r"training writing \(~?(\d+)\s+English pages\)", llms_text)
    return {
        "claimed_tech_pages": int(tech_m.group(1)) if tech_m else None,
        "claimed_training_pages": int(train_m.group(1)) if train_m else None,
    }


def main() -> None:
    sitemap_xml = fetch_text(SITEMAP_URL)
    llms_text = fetch_text(LLMS_URL)
    all_urls = extract_locs(sitemap_xml)
    tech_urls = filter_tech_articles(all_urls)
    training_urls = [u for u in all_urls if "/en/training/" in u]
    claims = parse_llms_claims(llms_text)

    rss_xml = build_rss(tech_urls)
    (OUT_DIR / "feed.xml").write_text(rss_xml, encoding="utf-8")

    audit = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "source_sitemap": SITEMAP_URL,
        "total_sitemap_urls": len(all_urls),
        "indexed_tech_articles": len(tech_urls),
        "indexed_training_urls": len(training_urls),
        "llms_txt_claims": claims,
        "tech_articles": [{"title": slug_to_title(u), "url": u} for u in tech_urls],
    }
    (OUT_DIR / "audit.json").write_text(json.dumps(audit, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: v for k, v in audit.items() if k != "tech_articles"}, indent=2))


if __name__ == "__main__":
    main()
