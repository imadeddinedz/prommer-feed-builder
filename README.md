# prommer-feed-builder

Live technical audit, drop-in publishing bundle, and press/booker kit built for [`prommer.net`](https://prommer.net), using only the Python standard library (zero external dependencies) plus GitHub Actions CI.

**Live interactive viewer:** https://imadeddinedz.github.io/prommer-feed-builder/

## Five real issues found live on `prommer.net` (2026-12-29)

1. **Broken `HTTP 410 Gone` link inside `/llms.txt`.** `/llms.txt` sends AI agents looking for advisory engagements to `https://prommer.net/en/services/advisory/`, which returns **`HTTP 410 Gone`** (method recorded in `audit.json`: `GET` 410). Active replacements return `HTTP 200`: `/en/tech/services/fractional-cio/` and `/en/tech/services/chief-technology-ai-officer/`.
2. **No RSS or Atom feed.** `/rss.xml`, `/feed.xml`, and `/atom.xml` all return `HTTP 404` (recorded in `audit.json`), and the homepage HTML contains no `<link rel="alternate" type="application/rss+xml">` or `application/atom+xml` discovery tags.
3. **Cloudflare HTML edge caching bypassed (`21/21` pages `cf-cache-status: DYNAMIC`).** Origin sets `Cache-Control: public, max-age=86400, s-maxage=604800, stale-while-revalidate=604800`, yet every checked HTML page misses the edge. Measured `/en/tech/ai-consulting/` TTFB at **6,187 ms** (true median across the 20 articles: **1,626 ms**; homepage **1,669 ms**, **433,197 bytes** raw UTF-8 HTML).
4. **3x duplicate entity `@id` in JSON-LD.** The homepage ships `14` separate `<script type="application/ld+json">` blocks; blocks `#0`, `#4`, and `#9` all define `@type: "Person"` with `@id: "https://prommer.net/#thomas-prommer"` with divergent fields.
5. **~7x to 8x drift between `/llms.txt` and `sitemap-0.xml`.** `/llms.txt` claims `~159` English tech pages and `~489` English training pages; live `sitemap-0.xml` lists `169` total URLs (`23` under `/en/tech/`, `57` under `/en/training/`).

## What this repo ships

- `build_feed.py`: live crawler & generator (supports `--offline` deterministic rebuilds from `fixtures/snapshot_2026_12_29.json`). Excludes the 3 undated `/services/` landing pages so feeds only contain editorial essays and press updates (`17` dated entries, newest-first). Uses paired-quote HTML attribute parsing so apostrophes inside double-quoted meta descriptions are never truncated.
- `feed.xml`: valid RSS 2.0 feed with full meta descriptions, categories, and `pubDate`s (deploy/serve at `/rss.xml` to match `<atom:link>` and `<head>` autodiscovery tags).
- `atom.xml`: valid Atom 1.0 feed.
- `schema-graph.json`: consolidated `@graph` collapsing `14` homepage JSON-LD blocks into `12` unique nodes (merging the 3 duplicate `#thomas-prommer` `Person` blocks and deduplicating list dicts by `@id` or `(@type, name)`).
- `llms-proposed.txt`: fact-checked replacement matching live `sitemap-0.xml` counts, fixing the dead `HTTP 410` advisory URL, and linking both feeds plus verified `/en/press/` and `/en/press/speaking/` pages.
- `audit.json`: full per-URL latency, byte size, `cf-cache-status`, JSON-LD block count, word count, and HTTP `link_checks` report (with recorded HTTP methods).
- `index.html`: 6-tab editorial viewer including a live searchable reader, cache latency audit, copyable RSS/Atom XML, `@graph` schema fix, `llms.txt` drift check, and a **Press & Podcast Booker Kit** built from live JSON-LD facts.
- `test_build_feed.py`: 12 unit tests covering XML validity, apostrophe preservation, escaping, sorting, service-page exclusion, `@id` and `alumniOf` dict merging, date parsing, and drift detection.
- `.github/workflows/ci.yml`: runs tests, `--offline` rebuild, and XML/JSON validation on push and PR.

## Recommended Cloudflare Cache Rule fix

```text
Expression: (http.request.uri.path eq "/" or starts_with(http.request.uri.path, "/en/"))
Action:     Cache eligibility = Eligible for cache
            Edge TTL          = Respect origin Cache-Control headers (s-maxage=604800)
```

## Run locally

```bash
python3 -m unittest test_build_feed.py -v
python3 build_feed.py --offline   # deterministic rebuild from captured fixture
python3 build_feed.py             # live re-crawl of prommer.net
```
