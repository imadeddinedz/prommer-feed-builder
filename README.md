# prommer-feed-builder

Small, zero-dependency RSS 2.0 feed generator and `llms.txt` vs `sitemap-0.xml` drift checker built for `https://prommer.net`.

## Why this exists
Checking `prommer.net` live on Dec 29, 2026 showed:
- `/rss.xml`, `/feed.xml`, and `/atom.xml` all return `HTTP 404` (no `<link rel="alternate" type="application/rss+xml">` on the homepage either).
- `/llms.txt` says `~159` English tech pages and `~489` English training pages, while `sitemap-0.xml` currently lists `169` total URLs (`20` `/en/tech/` articles and `57` `/en/training/` URLs).
- The homepage serves `432,675` bytes of HTML (`cf-cache-status: DYNAMIC`) with `14` separate JSON-LD `<script>` blocks.

## Run locally
```bash
python3 build_feed.py
python3 -m unittest test_build_feed.py -v
```

Outputs `feed.xml` (valid RSS 2.0 built strictly from real live URLs) and `audit.json`. Open `index.html` for the interactive viewer.
