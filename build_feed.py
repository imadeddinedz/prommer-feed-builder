#!/usr/bin/env python3
"""Generate real RSS 2.0 + Atom 1.0 feeds, a consolidated @graph JSON-LD block,
a fact-checked llms.txt proposal, and a structured performance/SEO audit for prommer.net.

Uses only the Python standard library (zero external dependencies).
Run with `--offline` to rebuild deterministically from fixtures/snapshot_2026_12_29.json.
"""

from __future__ import annotations

import argparse
import concurrent.futures
import html
import json
import re
import statistics
import time
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from email.utils import format_datetime
from pathlib import Path
from typing import Any

SITE = "https://prommer.net"
SITEMAP_URL = f"{SITE}/sitemap-0.xml"
LLMS_URL = f"{SITE}/llms.txt"
ROOT = Path(__file__).resolve().parent
FIXTURE_PATH = ROOT / "fixtures" / "snapshot_2026_12_29.json"


def fetch(url: str, timeout: int = 15) -> tuple[int, int, dict[str, str], bytes]:
    t0 = time.time()
    req = urllib.request.Request(
        url, headers={"User-Agent": "Mozilla/5.0 (compatible; prommer-feed-builder/3.0)"}
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        raw_bytes = resp.read()
        hdrs = {k.lower(): v for k, v in resp.headers.items()}
        return resp.status, int((time.time() - t0) * 1000), hdrs, raw_bytes


def extract_attr_value(tag_html: str, attr_name: str) -> str:
    """Extract an HTML attribute value using paired quotes so apostrophes inside double quotes stay intact."""
    m = re.search(rf'{attr_name}\s*=\s*(["\'])(.*?)\1', tag_html, re.I | re.S)
    return html.unescape(m.group(2)).strip() if m else ""


def extract_meta_content(body: str, key: str, value: str) -> str:
    for m in re.finditer(r"<meta\b[^>]*>", body, re.I | re.S):
        tag = m.group(0)
        if extract_attr_value(tag, key).lower() == value.lower():
            c = extract_attr_value(tag, "content")
            if c:
                return c
    return ""


def extract_link_href(body: str, rel_value: str) -> str:
    for m in re.finditer(r"<link\b[^>]*>", body, re.I | re.S):
        tag = m.group(0)
        if extract_attr_value(tag, "rel").lower() == rel_value.lower():
            h = extract_attr_value(tag, "href")
            if h:
                return h
    return ""


def extract_locs(sitemap_xml: str) -> list[str]:
    return re.findall(r"<loc>(.*?)</loc>", sitemap_xml)


def slug_to_title(url: str) -> str:
    slug = url.rstrip("/").split("/")[-1]
    acronyms = {"ai": "AI", "cto": "CTO", "cio": "CIO", "ceo": "CEO", "roi": "ROI", "it": "IT"}
    words = [acronyms.get(w.lower(), w.capitalize()) for w in slug.split("-") if w]
    return " ".join(words) or url


def filter_tech_pages(urls: list[str]) -> list[str]:
    skip_suffixes = ("/en/tech/", "/en/tech/guides/", "/en/tech/profile/")
    return sorted(
        {
            u
            for u in urls
            if "/en/tech/" in u and not any(u.endswith(s) for s in skip_suffixes)
        }
    )


def parse_iso_date(raw: str | None) -> datetime | None:
    if not raw:
        return None
    s = raw.strip()
    if s.endswith("Z"):
        s = s[:-1] + "+00:00"
    try:
        dt = datetime.fromisoformat(s)
        return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
    except ValueError:
        m = re.match(r"^(\d{4})-(\d{2})-(\d{2})", s)
        if m:
            return datetime(int(m.group(1)), int(m.group(2)), int(m.group(3)), tzinfo=timezone.utc)
        return None


def is_service_page(url: str) -> bool:
    return "/services/" in url


def classify_topic(url: str) -> str:
    if "/press/" in url:
        return "Press"
    if "/services/" in url:
        return "Services"
    if "agent" in url or "context-engineering" in url or "vibe-coding" in url:
        return "AI Agents"
    if any(k in url for k in ("fraud", "identity", "security")):
        return "Security"
    if any(k in url for k in ("bubble", "compute", "consulting", "predictability", "founder", "fractional")):
        return "Strategy"
    return "Leadership"


def inspect_article(url: str) -> dict[str, Any]:
    st, ms, hdrs, raw_bytes = fetch(url, timeout=15)
    body = raw_bytes.decode("utf-8", "ignore")
    ti_m = re.search(r"<title>(.*?)</title>", body, re.S | re.I)
    title = html.unescape(re.sub(r"\s+", " ", ti_m.group(1))).strip() if ti_m else ""
    title = re.sub(r"\s*[|\-—]\s*Thomas Prommer.*$", "", title).strip()

    desc = extract_meta_content(body, "name", "description")
    og_img = extract_meta_content(body, "property", "og:image")
    canon = extract_link_href(body, "canonical")

    pub_m = re.search(r'"datePublished"\s*:\s*"([^"]+)"', body)
    pub_val = pub_m.group(1) if pub_m else extract_meta_content(body, "property", "article:published_time") or None
    mod_m = re.search(r'"dateModified"\s*:\s*"([^"]+)"', body)

    h1_m = re.search(r"<h1[^>]*>(.*?)</h1>", body, re.S | re.I)
    h1 = html.unescape(re.sub(r"<[^>]+>", "", h1_m.group(1))).strip() if h1_m else ""

    main_m = re.search(r"<article[^>]*>(.*?)</article>", body, re.S | re.I) or re.search(
        r"<main[^>]*>(.*?)</main>", body, re.S | re.I
    )
    main_txt = re.sub(
        r"<script.*?</script>|<style.*?</style>|<[^>]+>",
        " ",
        main_m.group(1) if main_m else body,
        flags=re.S | re.I,
    )
    return {
        "url": url,
        "status": st,
        "ms": ms,
        "bytes": len(raw_bytes),
        "cf_cache": hdrs.get("cf-cache-status", ""),
        "title": title or h1 or slug_to_title(url),
        "description": desc,
        "og_image": og_img,
        "canonical": canon,
        "date_published": pub_val,
        "date_modified": mod_m.group(1) if mod_m else None,
        "word_count": len(main_txt.split()),
        "json_ld_blocks": len(re.findall(r"application/ld\+json", body, re.I)),
        "topic": classify_topic(url),
    }


def parse_llms_claims(llms_text: str) -> dict[str, int | None]:
    tech_m = re.search(r"Tech section.*?~?(\d+)\s+English pages", llms_text, re.S)
    train_m = re.search(r"Training section.*?~?(\d+)\s+English pages", llms_text, re.S)
    return {
        "claimed_tech_pages": int(tech_m.group(1)) if tech_m else None,
        "claimed_training_pages": int(train_m.group(1)) if train_m else None,
    }


def select_feed_entries(articles: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Keep editorial essays & press (exclude undated /services/ landing pages), sorted newest-first."""
    entries = [a for a in articles if not is_service_page(a["url"]) and a.get("status") == 200]
    entries.sort(
        key=lambda a: (parse_iso_date(a.get("date_published")) or datetime.min.replace(tzinfo=timezone.utc)),
        reverse=True,
    )
    return entries


def build_rss(entries: list[dict[str, Any]], built_at: datetime | None = None) -> str:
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

    for a in entries:
        item = ET.SubElement(ch, "item")
        ET.SubElement(item, "title").text = a["title"]
        ET.SubElement(item, "link").text = a["url"]
        ET.SubElement(item, "guid", {"isPermaLink": "true"}).text = a["url"]
        if a.get("description"):
            ET.SubElement(item, "description").text = a["description"]
        ET.SubElement(item, "category").text = a.get("topic") or "Tech & AI"
        dt = parse_iso_date(a.get("date_published"))
        if dt:
            ET.SubElement(item, "pubDate").text = format_datetime(dt)

    ET.indent(rss, space="  ")
    return '<?xml version="1.0" encoding="UTF-8"?>\n' + ET.tostring(rss, encoding="unicode") + "\n"


def build_atom(entries: list[dict[str, Any]], built_at: datetime | None = None) -> str:
    now = built_at or datetime.now(timezone.utc)
    ns = "http://www.w3.org/2005/Atom"
    ET.register_namespace("", ns)
    feed = ET.Element(f"{{{ns}}}feed")
    ET.SubElement(feed, f"{{{ns}}}id").text = f"{SITE}/en/tech/"
    ET.SubElement(feed, f"{{{ns}}}title").text = "Thomas Prommer - Tech & AI"
    ET.SubElement(feed, f"{{{ns}}}subtitle").text = (
        "Essays on AI-native operations, agentic engineering, and tech leadership."
    )
    ET.SubElement(feed, f"{{{ns}}}link", {"href": f"{SITE}/en/tech/", "rel": "alternate"})
    ET.SubElement(feed, f"{{{ns}}}link", {"href": f"{SITE}/atom.xml", "rel": "self"})
    ET.SubElement(feed, f"{{{ns}}}updated").text = now.isoformat().replace("+00:00", "Z")
    author = ET.SubElement(feed, f"{{{ns}}}author")
    ET.SubElement(author, f"{{{ns}}}name").text = "Thomas Prommer"

    for a in entries:
        entry = ET.SubElement(feed, f"{{{ns}}}entry")
        ET.SubElement(entry, f"{{{ns}}}id").text = a["url"]
        ET.SubElement(entry, f"{{{ns}}}title").text = a["title"]
        ET.SubElement(entry, f"{{{ns}}}link", {"href": a["url"], "rel": "alternate"})
        dt = parse_iso_date(a.get("date_modified") or a.get("date_published")) or now
        ET.SubElement(entry, f"{{{ns}}}updated").text = dt.isoformat().replace("+00:00", "Z")
        pub_dt = parse_iso_date(a.get("date_published"))
        if pub_dt:
            ET.SubElement(entry, f"{{{ns}}}published").text = pub_dt.isoformat().replace("+00:00", "Z")
        ET.SubElement(entry, f"{{{ns}}}category", {"term": a.get("topic") or "Tech & AI"})
        if a.get("description"):
            ET.SubElement(entry, f"{{{ns}}}summary").text = a["description"]

    ET.indent(feed, space="  ")
    return '<?xml version="1.0" encoding="UTF-8"?>\n' + ET.tostring(feed, encoding="unicode") + "\n"


def _entity_key(item: Any) -> str | None:
    if not isinstance(item, dict):
        return None
    if item.get("@id"):
        return f"id:{item['@id']}"
    if item.get("name"):
        return f"name:{item.get('@type', '')}:{str(item['name']).strip().lower()}"
    return None


def _merge_values(existing: Any, incoming: Any) -> Any:
    """Merge two JSON-LD values; dedupe list dicts by @id or (@type, name) and keep existing scalar on conflict."""
    if existing == incoming:
        return existing
    if isinstance(existing, list) and isinstance(incoming, list):
        out = list(existing)
        seen_exact = {json.dumps(x, sort_keys=True, ensure_ascii=False) for x in out}
        index_by_key = {k: idx for idx, x in enumerate(out) if (k := _entity_key(x)) is not None}
        for item in incoming:
            ek = _entity_key(item)
            if ek is not None and ek in index_by_key:
                idx = index_by_key[ek]
                out[idx] = _merge_values(out[idx], item)
                continue
            key = json.dumps(item, sort_keys=True, ensure_ascii=False)
            if key not in seen_exact:
                if ek is not None:
                    index_by_key[ek] = len(out)
                out.append(item)
                seen_exact.add(key)
        return out
    if isinstance(existing, list):
        return _merge_values(existing, [incoming])
    if isinstance(incoming, list):
        return _merge_values([existing], incoming)
    if isinstance(existing, dict) and isinstance(incoming, dict):
        merged = dict(existing)
        for k, v in incoming.items():
            merged[k] = _merge_values(merged[k], v) if k in merged else v
        return merged
    return existing


def consolidate_jsonld(blocks: list[dict[str, Any]]) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """Merge standalone JSON-LD script blocks into one @graph, deduplicating shared @id entities."""
    by_id: dict[str, dict[str, Any]] = {}
    id_counts: dict[str, int] = {}
    anonymous: list[dict[str, Any]] = []

    for raw in blocks:
        if not isinstance(raw, dict) or "_parse_error" in raw:
            continue
        node = {k: v for k, v in raw.items() if k != "@context"}
        nid = node.get("@id")
        if nid:
            id_counts[nid] = id_counts.get(nid, 0) + 1
            if nid in by_id:
                merged = dict(by_id[nid])
                for k, v in node.items():
                    merged[k] = _merge_values(merged[k], v) if k in merged else v
                by_id[nid] = merged
            else:
                by_id[nid] = node
        else:
            anonymous.append(node)

    dupes = [{"@id": k, "occurrences": v} for k, v in id_counts.items() if v > 1]
    graph = list(by_id.values()) + anonymous
    return {"@context": "https://schema.org", "@graph": graph}, dupes


def build_proposed_llms_txt(
    sitemap_total: int, tech_count: int, training_count: int, latest_entries: list[dict[str, Any]]
) -> str:
    top_lines = "\n".join(
        f"- [{a['title']}]({a['url']}): {a['description']}"
        for a in latest_entries[:8]
        if a.get("description")
    )
    return f"""# Thomas Prommer

> Technology executive (CTO/CIO) and AI strategy consultant writing first-hand on AI-native operations, agentic engineering, and hybrid endurance training (marathon, Ironman, HYROX).

## Feeds & Discovery
- [RSS 2.0 Feed]({SITE}/rss.xml): Tech & AI essays and press updates (generated as `feed.xml`; serve at `/rss.xml`).
- [Atom 1.0 Feed]({SITE}/atom.xml): Tech & AI essays and press updates.
- [Sitemap]({SITE}/sitemap-0.xml): {sitemap_total} indexed URLs currently in sitemap-0.xml.

## Start here
- [Home]({SITE}/): Overview of both pillars.
- [About]({SITE}/en/about-thomas-prommer/): Background, roles, and how both pillars connect.
- [Fractional CIO]({SITE}/en/tech/services/fractional-cio/): Active advisory & IT strategy page (replaces dead /en/services/advisory/ HTTP 410).
- [CTAIO Services]({SITE}/en/tech/services/chief-technology-ai-officer/): Active Chief Technology & AI Officer page.
- [Ask Tom]({SITE}/en/ask-tom/): Direct questions.
- [Press]({SITE}/en/press/): Press coverage, media kit, and mentions.
- [Speaking]({SITE}/en/press/speaking/): Panels, conferences, and speaking inquiries.

## Technology leadership ({tech_count} indexed URLs under /en/tech/)
{top_lines}

## Hybrid endurance training ({training_count} indexed URLs under /en/training/)
- [Training section]({SITE}/en/training/): HYROX, marathon, and Ironman preparation guides.

## Related properties
- [We The Flywheel](https://wetheflywheel.com/): AI-native, agentic-led digital studio.
- [CTAIO](https://ctaio.dev/): Community and newsletter on the CTO + CIO + AI convergence.
- [Flywheel Motion](https://flywheelmotion.com/): Discoverability practice.
"""


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--offline", action="store_true", help="Rebuild deterministically from fixtures/snapshot_2026_12_29.json"
    )
    args = parser.parse_args()

    if args.offline:
        snap = json.loads(FIXTURE_PATH.read_text(encoding="utf-8"))
        llms_text = snap.get("llms_txt", "")
    else:
        hst, hms, hhdrs, home_bytes = fetch(f"{SITE}/")
        home_html = home_bytes.decode("utf-8", "ignore")
        ld_raw_strs = re.findall(
            r'<script[^>]+type=["\']application/ld\+json["\'][^>]*>(.*?)</script>',
            home_html,
            re.S | re.I,
        )
        ld_parsed = [json.loads(b.strip()) for b in ld_raw_strs if b.strip().startswith("{")]
        _, _, _, sm_bytes = fetch(SITEMAP_URL)
        _, _, _, llms_bytes = fetch(LLMS_URL)
        sm_xml = sm_bytes.decode("utf-8", "ignore")
        llms_text = llms_bytes.decode("utf-8", "ignore")
        locs = extract_locs(sm_xml)
        tech_urls = filter_tech_pages(locs)
        with concurrent.futures.ThreadPoolExecutor(max_workers=8) as ex:
            articles = list(ex.map(inspect_article, tech_urls))
        sections: dict[str, int] = {}
        for u in locs:
            parts = u.replace(f"{SITE}/", "").strip("/").split("/")
            key = "/".join(parts[:2]) if len(parts) >= 2 else parts[0]
            sections[key] = sections.get(key, 0) + 1
        link_checks = []
        for u, method in [
            (f"{SITE}/rss.xml", "HEAD"),
            (f"{SITE}/feed.xml", "HEAD"),
            (f"{SITE}/atom.xml", "HEAD"),
            (f"{SITE}/en/services/advisory/", "GET"),
            (f"{SITE}/en/newsletter/", "HEAD"),
            (f"{SITE}/en/press/", "HEAD"),
            (f"{SITE}/en/press/speaking/", "GET"),
            (f"{SITE}/en/sitemap/", "HEAD"),
            (f"{SITE}/sitemap-0.xml", "HEAD"),
            (f"{SITE}/book-onboarding/", "HEAD"),
        ]:
            try:
                req = urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0"}, method=method)
                with urllib.request.urlopen(req, timeout=10) as r:
                    link_checks.append({"url": u, "status": r.status, "method": method})
            except urllib.error.HTTPError as e:
                link_checks.append({"url": u, "status": e.code, "method": method})
            except Exception as e:
                link_checks.append({"url": u, "status": 0, "method": method, "error": str(e)[:60]})
        snap = {
            "captured_at_utc": datetime.now(timezone.utc).isoformat(),
            "home": {
                "status": hst,
                "ms": hms,
                "bytes": len(home_bytes),
                "cf_cache_status": hhdrs.get("cf-cache-status", ""),
                "cache_control": hhdrs.get("cache-control", ""),
                "json_ld_count": len(ld_parsed),
                "json_ld_raw": ld_parsed,
            },
            "sitemap_total": len(locs),
            "sitemap_sections": sections,
            "llms_txt": llms_text,
            "link_checks": link_checks,
            "articles": articles,
        }

    built_at = parse_iso_date(snap.get("captured_at_utc")) or datetime.now(timezone.utc)
    entries = select_feed_entries(snap["articles"])
    service_pages = [a for a in snap["articles"] if is_service_page(a["url"])]
    rss_xml = build_rss(entries, built_at=built_at)
    atom_xml = build_atom(entries, built_at=built_at)

    graph_doc, dupes = consolidate_jsonld(snap["home"]["json_ld_raw"])
    claims = parse_llms_claims(llms_text)
    en_tech_count = snap["sitemap_sections"].get("en/tech", len(snap["articles"]))
    en_train_count = snap["sitemap_sections"].get("en/training", 0)
    proposed_llms = build_proposed_llms_txt(
        snap["sitemap_total"], en_tech_count, en_train_count, entries
    )

    dynamic_count = sum(
        1 for a in snap["articles"] if (a.get("cf_cache") or "").upper() == "DYNAMIC"
    ) + (1 if (snap["home"].get("cf_cache_status") or "").upper() == "DYNAMIC" else 0)
    total_checked = len(snap["articles"]) + 1
    latencies = sorted(a["ms"] for a in snap["articles"] if a.get("ms"))
    median_ms = round(statistics.median(latencies)) if latencies else 0
    slowest = max(snap["articles"], key=lambda a: a.get("ms") or 0)

    (ROOT / "feed.xml").write_text(rss_xml, encoding="utf-8")
    (ROOT / "atom.xml").write_text(atom_xml, encoding="utf-8")
    (ROOT / "llms-proposed.txt").write_text(proposed_llms, encoding="utf-8")
    (ROOT / "schema-graph.json").write_text(
        json.dumps(graph_doc, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )

    audit = {
        "generated_at_utc": built_at.isoformat(),
        "source_sitemap": SITEMAP_URL,
        "home": {
            "status": snap["home"]["status"],
            "ms": snap["home"]["ms"],
            "bytes": snap["home"]["bytes"],
            "cf_cache_status": snap["home"]["cf_cache_status"],
            "cache_control": snap["home"]["cache_control"],
            "json_ld_blocks_before": snap["home"]["json_ld_count"],
            "json_ld_nodes_after": len(graph_doc["@graph"]),
            "duplicate_entity_ids": dupes,
        },
        "cache_summary": {
            "pages_checked": total_checked,
            "cf_dynamic_count": dynamic_count,
            "median_article_ms": median_ms,
            "slowest_article_url": slowest["url"],
            "slowest_article_ms": slowest["ms"],
        },
        "sitemap_total": snap["sitemap_total"],
        "sitemap_sections": snap["sitemap_sections"],
        "en_tech_indexed": en_tech_count,
        "en_training_indexed": en_train_count,
        "llms_txt_claims": claims,
        "feed_entries_count": len(entries),
        "service_pages_excluded_from_feed": len(service_pages),
        "link_checks": snap.get("link_checks", []),
        "entries": entries,
        "service_pages": service_pages,
        "all_articles_by_latency": sorted(
            snap["articles"], key=lambda a: -(a.get("ms") or 0)
        ),
    }
    (ROOT / "audit.json").write_text(
        json.dumps(audit, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(
        json.dumps(
            {
                "feed_entries": len(entries),
                "service_excluded": len(service_pages),
                "cf_dynamic": f"{dynamic_count}/{total_checked}",
                "median_ms": median_ms,
                "slowest_ms": slowest["ms"],
                "ld_before_after": f"{snap['home']['json_ld_count']} -> {len(graph_doc['@graph'])}",
                "duplicate_ids": dupes,
                "llms_claims": claims,
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
