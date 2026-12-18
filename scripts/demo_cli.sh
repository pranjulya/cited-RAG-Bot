#!/usr/bin/env bash
# End-to-end CLI demo against a running stack (docker compose or from source).
# Needs only bash and curl. Usage:  ./scripts/demo_cli.sh
# Optional: API_URL (default http://localhost:8000), API_KEY (default replace-me).
set -euo pipefail

API_URL="${API_URL:-http://localhost:8000}"
API_KEY="${API_KEY:-replace-me}"
PDF="$(cd "$(dirname "$0")/.." && pwd)/samples/acme-hr-policy.pdf"
AUTH="Authorization: Bearer ${API_KEY}"

# Pull one string field out of a flat JSON response without needing jq or python.
field() { grep -o "\"$1\":\"[^\"]*\"" | head -n 1 | cut -d'"' -f4; }

step() { printf '\n\033[1;36m==> %s\033[0m\n' "$*"; }

step "Health and readiness"
echo "GET /health -> $(curl -sS "$API_URL/health")"
echo "GET /ready  -> $(curl -sS "$API_URL/ready")"

step "Create a collection"
collection_id=$(curl -sS -X POST "$API_URL/v1/collections" -H "$AUTH" \
  -H 'Content-Type: application/json' -d '{"name":"demo-hr-policies"}' | field collection_id)
echo "collection_id = $collection_id"

step "Upload samples/acme-hr-policy.pdf"
document_id=$(curl -sS -X POST "$API_URL/v1/collections/$collection_id/documents" -H "$AUTH" \
  -F "file=@${PDF};type=application/pdf" | field document_id)
echo "document_id   = $document_id (status QUEUED)"

step "Wait for the worker to parse, chunk and index the PDF"
status=""
for _ in $(seq 1 60); do
  status=$(curl -sS "$API_URL/v1/documents/$document_id" -H "$AUTH" | field status)
  echo "status = $status"
  case "$status" in READY) break ;; FAILED) exit 1 ;; esac
  sleep 1
done
[ "$status" = "READY" ] || { echo "Document did not become READY. Is the worker running?"; exit 1; }

ask() {
  local response
  response=$(curl -sS -X POST "$API_URL/v1/collections/$collection_id/query" -H "$AUTH" \
    -H 'Content-Type: application/json' -d "{\"question\":\"$1\"}")
  echo "Q: $1"
  echo "status   : $(echo "$response" | field status)"
  echo "answer   : $(echo "$response" | field answer | sed 's/\\n/ /g')"
  local page
  page=$(echo "$response" | grep -o '"citations":\[{[^]]*' | grep -o '"page_start":[0-9]*' | head -n 1 | cut -d: -f2 || true)
  if [ -n "$page" ]; then
    echo "citation : acme-hr-policy.pdf, page $page"
  else
    echo "citation : none (reason: $(echo "$response" | field reason))"
  fi
}

step "Ask a question the PDF answers"
ask "How many days of paid annual leave do employees get?"

step "Ask a question the PDF does not answer"
ask "What is the dress code?"

printf '\n\033[1;32mDone.\033[0m Open http://localhost:8080/chat (key: %s) to try the browser UI.\n' "$API_KEY"
