#!/bin/bash
# Fetch webpage content via Serper.dev Scrape API
# Usage: fetch.sh <url>
# Output: Markdown-formatted page content
# Requires SERPER_API_KEY environment variable

set -euo pipefail

if [ -z "${SERPER_API_KEY:-}" ]; then
  echo "Error: SERPER_API_KEY not set" >&2
  exit 1
fi

url="${1:?Usage: fetch.sh <url>}"

response=$(curl -s -X POST 'https://scrape.serper.dev' \
  -H 'Content-Type: application/json' \
  -H "X-API-KEY: ${SERPER_API_KEY}" \
  -d "{\"url\": \"${url}\"}")

echo "$response" | jq -r '
# Title + source
"# \(.metadata.title // "Untitled Page")",
"_Source: \(.metadata.url // empty // "unknown")_\n",

# Page description if available
(if .metadata.description then
  "> \(.metadata.description)\n"
else empty end),

# Main content
"---\n",
(.text // "No content extracted.")
'
