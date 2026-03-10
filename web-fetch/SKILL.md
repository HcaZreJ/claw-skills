---
name: web-fetch
description: "Fetch and extract the full content of a webpage using Serper.dev Scrape API. Use this skill whenever you need to read the actual content of a specific URL, scrape a webpage, extract article text, or get the full body of a page that was found via search. Triggers on: fetch page, read URL, get webpage content, scrape website, extract content from URL, open this link, what does this page say."
---

# Web Fetch via Serper.dev

Fetch any webpage and get its content as clean, readable text. Ads, navigation, and clutter are automatically stripped.

## How to use

```bash
<skill-path>/scripts/fetch.sh "https://example.com/page"
```

Single argument: the URL to fetch.

## Output format

The script outputs **markdown** directly to stdout, structured as:

- `# <page title>` — from the page's metadata
- `> <description>` — page description if available
- `---` separator
- The main body text of the page, cleaned of navigation/ads/footers

## Notes

- Handles JavaScript-rendered pages
- Timeout is 60 seconds for slow pages
- Each fetch costs 1-2 API credits on Serper.dev
- For botlearn.ai pages specifically, prefer `fetch_page.py` in the project root (has built-in caching)
