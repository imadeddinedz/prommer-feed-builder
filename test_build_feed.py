import unittest
import xml.etree.ElementTree as ET
from build_feed import slug_to_title, filter_tech_articles, build_rss, parse_llms_claims


class TestBuildFeed(unittest.TestCase):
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
            "https://prommer.net/en/tech/ai-consulting/",
            "https://prommer.net/en/training/hyrox/",
        ]
        self.assertEqual(
            filter_tech_articles(urls),
            ["https://prommer.net/en/tech/ai-consulting/"],
        )

    def test_build_rss_is_valid_xml(self):
        xml_str = build_rss(["https://prommer.net/en/tech/ai-consulting/"])
        root = ET.fromstring(xml_str)
        items = root.findall("./channel/item")
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0].find("title").text, "AI Consulting")

    def test_parse_llms_claims(self):
        sample = "Tech section (~159 English pages). training writing (~489 English pages)."
        self.assertEqual(
            parse_llms_claims(sample),
            {"claimed_tech_pages": 159, "claimed_training_pages": 489},
        )


if __name__ == "__main__":
    unittest.main()
