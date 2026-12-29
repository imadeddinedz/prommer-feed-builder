import unittest
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from build_feed import (
    build_atom,
    build_proposed_llms_txt,
    build_rss,
    classify_topic,
    consolidate_jsonld,
    extract_meta_content,
    filter_tech_pages,
    parse_iso_date,
    parse_llms_claims,
    select_feed_entries,
    slug_to_title,
)


class TestBuildFeed(unittest.TestCase):
    def setUp(self):
        self.sample_articles = [
            {
                "url": "https://prommer.net/en/tech/older/",
                "status": 200,
                "title": "Older Essay & Notes",
                "description": "Tests <escaping> & quotes.",
                "date_published": "2025-01-10",
                "topic": "Strategy",
            },
            {
                "url": "https://prommer.net/en/tech/newer/",
                "status": 200,
                "title": "The Founder Is the Ad",
                "description": "Newest essay.",
                "date_published": "2026-12-15",
                "topic": "Strategy",
            },
            {
                "url": "https://prommer.net/en/tech/services/fractional-cio/",
                "status": 200,
                "title": "Fractional CIO",
                "description": "Service landing page.",
                "date_published": None,
                "topic": "Services",
            },
        ]

    def test_slug_to_title_acronyms(self):
        self.assertEqual(
            slug_to_title("https://prommer.net/en/tech/ai-agents-non-human-identity/"),
            "AI Agents Non Human Identity",
        )
        self.assertEqual(
            slug_to_title("https://prommer.net/en/tech/deepfake-ceo-fraud/"),
            "Deepfake CEO Fraud",
        )

    def test_filter_skips_index_pages(self):
        urls = [
            "https://prommer.net/en/tech/",
            "https://prommer.net/en/tech/guides/",
            "https://prommer.net/en/tech/profile/",
            "https://prommer.net/en/tech/ai-consulting/",
            "https://prommer.net/en/training/hyrox/",
        ]
        self.assertEqual(
            filter_tech_pages(urls),
            ["https://prommer.net/en/tech/ai-consulting/"],
        )

    def test_select_feed_entries_sorts_newest_and_excludes_services(self):
        entries = select_feed_entries(self.sample_articles)
        self.assertEqual(len(entries), 2)
        self.assertEqual(entries[0]["title"], "The Founder Is the Ad")
        self.assertEqual(entries[1]["title"], "Older Essay & Notes")

    def test_build_rss_escapes_and_includes_real_fields(self):
        entries = select_feed_entries(self.sample_articles)
        xml_str = build_rss(entries, built_at=datetime(2026, 12, 29, tzinfo=timezone.utc))
        root = ET.fromstring(xml_str)
        items = root.findall("./channel/item")
        self.assertEqual(len(items), 2)
        self.assertEqual(items[0].find("title").text, "The Founder Is the Ad")
        self.assertEqual(items[1].find("description").text, "Tests <escaping> & quotes.")
        self.assertIsNotNone(items[0].find("pubDate"))

    def test_build_atom_is_valid_xml(self):
        entries = select_feed_entries(self.sample_articles)
        xml_str = build_atom(entries, built_at=datetime(2026, 12, 29, tzinfo=timezone.utc))
        root = ET.fromstring(xml_str)
        ns = {"a": "http://www.w3.org/2005/Atom"}
        atom_entries = root.findall("a:entry", ns)
        self.assertEqual(len(atom_entries), 2)
        self.assertEqual(atom_entries[0].find("a:title", ns).text, "The Founder Is the Ad")
        self.assertTrue(atom_entries[0].find("a:updated", ns).text.endswith("Z"))

    def test_consolidate_jsonld_merges_duplicate_ids_losslessly(self):
        blocks = [
            {
                "@context": "https://schema.org",
                "@type": "Person",
                "@id": "https://prommer.net/#thomas-prommer",
                "name": "Thomas Prommer",
                "knowsAbout": ["AI Strategy", "CTO"],
            },
            {
                "@context": "https://schema.org",
                "@type": "Person",
                "@id": "https://prommer.net/#thomas-prommer",
                "knowsAbout": ["CTO", "Cloud"],
                "award": ["CTO Craft 100 2026"],
            },
            {"@context": "https://schema.org", "@type": "WebSite", "name": "Thomas Prommer"},
        ]
        graph_doc, dupes = consolidate_jsonld(blocks)
        self.assertEqual(len(graph_doc["@graph"]), 2)
        self.assertEqual(dupes, [{"@id": "https://prommer.net/#thomas-prommer", "occurrences": 2}])
        person = graph_doc["@graph"][0]
        self.assertEqual(person["knowsAbout"], ["AI Strategy", "CTO", "Cloud"])
        self.assertEqual(person["award"], ["CTO Craft 100 2026"])

    def test_parse_iso_date_variants(self):
        self.assertEqual(parse_iso_date("2026-12-15").year, 2026)
        self.assertEqual(parse_iso_date("2026-10-28T09:00:00+08:00").day, 28)
        self.assertIsNone(parse_iso_date(None))

    def test_parse_llms_claims(self):
        sample = "## Technology leadership\n- [Tech section](...): (~159 English pages).\n## Hybrid endurance training\n- [Training section](...): (~489 English pages)."
        self.assertEqual(
            parse_llms_claims(sample),
            {"claimed_tech_pages": 159, "claimed_training_pages": 489},
        )

    def test_classify_topic(self):
        self.assertEqual(classify_topic("https://prommer.net/en/tech/deepfake-ceo-fraud/"), "Security")
        self.assertEqual(classify_topic("https://prommer.net/en/tech/press/global-cio-100/"), "Press")
        self.assertEqual(classify_topic("https://prommer.net/en/tech/services/fractional-cio/"), "Services")

    def test_extract_meta_content_preserves_apostrophes(self):
        html_doc = (
            '<meta name="description" content="A cloned voice cost Intesa Sanpaolo\'s private bank '
            '€95 million and changed the founder\'s rulebook.">'
        )
        self.assertEqual(
            extract_meta_content(html_doc, "name", "description"),
            "A cloned voice cost Intesa Sanpaolo's private bank €95 million and changed the founder's rulebook.",
        )

    def test_consolidate_jsonld_dedupes_list_dicts_by_name(self):
        blocks = [
            {
                "@context": "https://schema.org",
                "@type": "Person",
                "@id": "https://prommer.net/#thomas-prommer",
                "alumniOf": [{"@type": "CollegeOrUniversity", "name": "Carnegie Mellon University"}],
            },
            {
                "@context": "https://schema.org",
                "@type": "Person",
                "@id": "https://prommer.net/#thomas-prommer",
                "alumniOf": [
                    {
                        "@type": "CollegeOrUniversity",
                        "name": "Carnegie Mellon University",
                        "sameAs": "https://www.cmu.edu",
                    }
                ],
            },
        ]
        graph_doc, dupes = consolidate_jsonld(blocks)
        alumni = graph_doc["@graph"][0]["alumniOf"]
        self.assertEqual(len(alumni), 1)
        self.assertEqual(alumni[0]["sameAs"], "https://www.cmu.edu")
        self.assertEqual(dupes[0]["occurrences"], 2)

    def test_proposed_llms_txt_uses_live_counts(self):
        out = build_proposed_llms_txt(169, 23, 57, select_feed_entries(self.sample_articles))
        self.assertIn("169 indexed URLs", out)
        self.assertIn("23 indexed URLs under /en/tech/", out)
        self.assertIn("57 indexed URLs under /en/training/", out)
        self.assertIn("https://prommer.net/rss.xml", out)


if __name__ == "__main__":
    unittest.main()
