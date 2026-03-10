#!/bin/bash
# Web search via Serper.dev Google Search API
# Usage: search.sh <query> [num] [gl] [hl]
# Output: Markdown-formatted search results
# Requires SERPER_API_KEY environment variable

set -euo pipefail

if [ -z "${SERPER_API_KEY:-}" ]; then
  echo "Error: SERPER_API_KEY not set" >&2
  exit 1
fi

query="${1:?Usage: search.sh <query> [num] [gl] [hl]}"
num="${2:-10}"
gl="${3:-us}"
hl="${4:-en}"

response=$(curl -s -X POST 'https://google.serper.dev/search' \
  -H 'Content-Type: application/json' \
  -H "X-API-KEY: ${SERPER_API_KEY}" \
  -d "{\"q\": \"${query}\", \"num\": ${num}, \"gl\": \"${gl}\", \"hl\": \"${hl}\"}")

echo "$response" | jq -r '
# Header
"# Search: \(.searchParameters.q)\n",

# Knowledge Graph (if present)
(if .knowledgeGraph then
  "## Knowledge Graph: \(.knowledgeGraph.title)\n",
  (if .knowledgeGraph.type then "- **Type**: \(.knowledgeGraph.type)" else empty end),
  (if .knowledgeGraph.description then "- **Description**: \(.knowledgeGraph.description)" else empty end),
  (if .knowledgeGraph.attributes then
    (.knowledgeGraph.attributes | to_entries[] | "- **\(.key)**: \(.value)")
  else empty end),
  ""
else empty end),

# Organic results
"## Results\n",
(.organic // [] | to_entries[] |
  "\(.value.position). **[\(.value.title)](\(.value.link))**",
  (if .value.date then "   _\(.value.date)_" else empty end),
  "   \(.value.snippet // "No snippet")",
  ""
),

# People Also Ask (if present)
(if (.peopleAlsoAsk // [] | length) > 0 then
  "## People Also Ask\n",
  (.peopleAlsoAsk[] |
    "- **\(.question)**",
    "  \(.snippet // "No answer")",
    "  [Source](\(.link))",
    ""
  )
else empty end),

# Related Searches (if present)
(if (.relatedSearches // [] | length) > 0 then
  "## Related Searches\n",
  ([.relatedSearches[].query] | join(" | "))
else empty end)
'
