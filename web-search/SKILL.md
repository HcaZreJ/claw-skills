---
name: web-search
description: "Search the web using Serper.dev Google Search API to find relevant pages, articles, documentation, and information. Use this skill whenever you need to look up current information, find web pages on a topic, research a question that requires up-to-date knowledge, or when the user asks you to search/google something. Triggers on: web search, google, look up, find information online, search the internet, what is the latest, current information about."
---

# Web Search via Serper.dev

Search Google and get results as clean markdown: numbered results with titles, links, snippets, plus knowledge graph and related questions when available.

## How to use

```bash
<skill-path>/scripts/search.sh "your search query" [num] [gl] [hl]
```

| Arg | Default | Description |
|-----|---------|-------------|
| 1 | required | Search query. Supports Google operators: `site:`, `filetype:`, `intitle:`, `"exact phrase"`, `-exclude` |
| 2 | 10 | Number of results (keep at 10 or fewer to conserve API credits) |
| 3 | us | Country code (`cn`, `jp`, `uk`, etc.) |
| 4 | en | Language code (`zh-cn`, `ja`, `fr`, etc.) |

## Output format

The script outputs **markdown** directly to stdout, structured as:

- `# Search: <query>` — header
- `## Knowledge Graph` — title, type, description, attributes (when available)
- `## Results` — numbered list, each with **linked title**, date (if any), and snippet
- `## People Also Ask` — related questions with answers and source links
- `## Related Searches` — pipe-separated list of follow-up queries

## Typical workflow

1. Run this skill to find relevant pages
2. Review the snippets to pick the most useful URLs
3. Use **web-fetch** to get the full content of specific pages
