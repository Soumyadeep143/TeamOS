#!/usr/bin/env bash
# Probe a deployed TeamOS API and fail loudly if it is not the service we think it is.
#
# A deploy status is not evidence. Each check answers a question a person would ask: is it up, is it
# the newest code, does it refuse anonymous callers, and does CORS name the landing origin rather
# than a wildcard.
set -uo pipefail
BASE=${1:?usage: probe_deployed_api.sh https://teamos-api.onrender.com}
LANDING=https://teamos-landing.vercel.app
FAIL=0

check() {
  if [ "$2" -eq 0 ]; then printf '  ok    %s%s\n' "$1" "${3:+ ($3)}"; else printf '  FAIL  %s%s\n' "$1" "${3:+ ($3)}"; FAIL=1; fi
}

echo "probing $BASE"

HEALTH=$(curl -s -m 20 -w '\n%{http_code} %{content_type}' "$BASE/health")
CODE=$(printf '%s' "$HEALTH" | tail -1)
BODY=$(printf '%s' "$HEALTH" | head -1)
[ "${CODE%% *}" = "200" ] && printf '%s' "$BODY" | grep -q '"status":"online"'
check "health answers online" $? "status $CODE"

# A 200 is not a health answer. Where a frontend build exists, a single-page catch-all can answer
# /health with index.html and a 200, and a status-code probe calls that healthy. The content type and
# the body are what tell the difference.
printf '%s' "$CODE" | grep -qi 'application/json'
check "health answers JSON rather than an HTML fallback" $? "$CODE"

NOTFOUND=$(curl -s -m 20 -o /dev/null -w '%{http_code} %{content_type}' "$BASE/definitely-not-a-route")
printf '%s' "$NOTFOUND" | grep -q '^404'
check "an unknown path 404s, so no catch-all is answering" $? "$NOTFOUND"

printf '%s' "$BODY" | grep -q '"auth_mode":"supabase"'
check "auth mode is supabase, the only mode production accepts" $? ""

SPEC=$(curl -s -m 20 "$BASE/openapi.json")
printf '%s' "$SPEC" | grep -q '/workspace/{workspace_id}/webhooks'
check "the deployed code has the webhook routes" $? ""

printf '%s' "$SPEC" | grep -q '"kind"'
check "the deployed code has the destination kind field" $? ""

ANON=$(curl -s -m 20 -o /dev/null -w '%{http_code}' "$BASE/workspace/anything/webhooks")
[ "$ANON" = "401" ] || [ "$ANON" = "403" ]
check "an anonymous call is refused" $? "status $ANON"

ACAO=$(curl -s -m 20 -o /dev/null -D - -H "Origin: $LANDING" "$BASE/health" | tr -d '\r' | grep -i '^access-control-allow-origin:' | head -1)
printf '%s' "$ACAO" | grep -q "$LANDING"
check "CORS allows the landing origin" $? "${ACAO:-no header}"

FOREIGN=$(curl -s -m 20 -o /dev/null -D - -H "Origin: https://evil.example" "$BASE/health" | tr -d '\r' | grep -i '^access-control-allow-origin:' | head -1)
[ -z "$FOREIGN" ]
check "CORS does not answer a foreign origin" $? "${FOREIGN:-no header}"

echo
if [ "$FAIL" -eq 0 ]; then echo "PASS: $BASE is the service we expect"; else echo "FAIL: $BASE is not the service we expect"; fi
exit "$FAIL"
