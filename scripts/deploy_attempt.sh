#!/usr/bin/env bash
# One deployment attempt for TeamOS, and what to do with the answer.
#
# Run it once per wake. It never retries internally: a refusal creates no deployment and spends
# nothing, so the retry cadence belongs to the wake, not to a loop inside a script that would hammer
# the account's shared cap.
#
#   ./scripts/deploy_attempt.sh            attempt once and report
#   ./scripts/deploy_attempt.sh --state    report state only, attempt nothing
set -uo pipefail
cd "$(dirname "$0")/.." || exit 1

TOKEN=$(cat "$HOME/.vault/vercel-access-token-27b10d/password")
GH_USER=$(cat "$HOME/.vault/github-push-soumyadeep143-6d74bb/username")
GH_PASS=$(cat "$HOME/.vault/github-push-soumyadeep143-6d74bb/password")
TEAM=team_bzeDCv7VV3kHcfhuU9gq8yKQ
PROJECT=prj_kY3eeLSwkVirlJ9QVJBZuEo6LckB
NAME=teamos-landing
DOMAIN=teamos-landing.vercel.app
REPO_ID=1288253651

git fetch origin --quiet 2>/dev/null
UNPUSHED=$(git rev-list --count origin/main..HEAD)
HEAD_SHA=$(git rev-parse HEAD)
ORIGIN_SHA=$(git rev-parse origin/main)

deployment_state() {
  curl -s -H "Authorization: Bearer $TOKEN" \
    "https://api.vercel.com/v6/deployments?projectId=$PROJECT&teamId=$TEAM&limit=5" \
    | jq -c --arg sha "$1" '[.deployments[] | select(.meta.githubCommitSha == $sha)][0] | {uid, state, url, created: .createdAt}'
}

if [ "${1:-}" = "--state" ]; then
  echo "unpushed=$UNPUSHED head=$HEAD_SHA origin=$ORIGIN_SHA"
  echo "deployment for head: $(deployment_state "$HEAD_SHA")"
  echo "deployment for origin: $(deployment_state "$ORIGIN_SHA")"
  exit 0
fi

if [ "$UNPUSHED" -gt 0 ]; then
  MODE=push
  PUSH_OUT=$(git push "https://$GH_USER:$GH_PASS@github.com/Soumyadeep143/TeamOS.git" HEAD:main 2>&1)
  git fetch origin --quiet 2>/dev/null
  TARGET_SHA=$(git rev-parse origin/main)
  echo "mode=push target=$TARGET_SHA"
  echo "$PUSH_OUT" | tail -2
  # A refused push leaves a commit status behind within seconds, so read that rather than waiting for a
  # deployment record that will never be created.
  sleep 8
  STATUS=$(curl -s -u "$GH_USER:$GH_PASS" \
    "https://api.github.com/repos/Soumyadeep143/TeamOS/commits/$TARGET_SHA/status" \
    | jq -r '.statuses[0].description // ""')
  echo "commit status: ${STATUS:-none yet}"
  case "$STATUS" in
    *"rate limited"*) echo "refused"; exit 0 ;;
  esac
else
  MODE=api
  TARGET_SHA=$ORIGIN_SHA
  echo "mode=api target=$TARGET_SHA"
  POSTED=$(curl -s -X POST "https://api.vercel.com/v13/deployments?teamId=$TEAM" \
    -H "Authorization: Bearer $TOKEN" -H "Content-Type: application/json" \
    -d "{\"name\":\"$NAME\",\"project\":\"$PROJECT\",\"target\":\"production\",\"gitSource\":{\"type\":\"github\",\"repoId\":$REPO_ID,\"ref\":\"main\",\"sha\":\"$TARGET_SHA\"}}" \
    -w '\n%{http_code}')
  HTTP=$(printf '%s' "$POSTED" | tail -1)
  BODY=$(printf '%s' "$POSTED" | sed '$d')
  echo "post returned HTTP $HTTP"
  printf '%s' "$BODY" | jq -c '{uid, state, error: .error.message, code: .error.code}'
  # A refusal is the answer and it arrives immediately; waiting for a build that was
  # never created only holds the call open.
  if printf '%s' "$BODY" | jq -e '.error.code? // empty' >/dev/null 2>&1; then
    echo "refused"
    exit 0
  fi
fi

# Give the build a chance to be created; a refusal shows up within seconds and a real build takes
# minutes, so this looks briefly and then stops rather than holding the shell open for the whole build.
for _ in $(seq 1 6); do
  STATE=$(deployment_state "$TARGET_SHA")
  echo "poll: $STATE"
  case "$STATE" in
    *'"state":"READY"'*) break ;;
    *'"state":"ERROR"'*|*'"state":"CANCELED"'*) break ;;
  esac
  sleep 10
done

# A git deploy does not take the production domain by itself, so assign the alias when the
# deployment is READY and the domain does not already serve it.
if echo "$STATE" | grep -q '"state":"READY"'; then
  DEP_ID=$(echo "$STATE" | jq -r '.uid')
  SERVED=$(curl -s "https://$DOMAIN/" | grep -o 'assets/index-[A-Za-z0-9_-]*\.js' | head -1)
  echo "serving=$SERVED deployment=$DEP_ID"
  ALIASED=$(curl -s -H "Authorization: Bearer $TOKEN" \
    "https://api.vercel.com/v4/aliases?teamId=$TEAM&limit=100" | jq -r --arg d "$DOMAIN" '[.aliases[]? | select(.alias==$d)][0].deploymentId // empty')
  if [ "$ALIASED" != "$DEP_ID" ]; then
    echo "alias points at '${ALIASED:-nothing}'; assigning"
    curl -s -X POST "https://api.vercel.com/v2/deployments/$DEP_ID/aliases?teamId=$TEAM" \
      -H "Authorization: Bearer $TOKEN" -H "Content-Type: application/json" \
      -d "{\"alias\":\"$DOMAIN\"}" | jq -c '{alias, error: .error.message}'
    sleep 20
    echo "serving now=$(curl -s "https://$DOMAIN/" | grep -o 'assets/index-[A-Za-z0-9_-]*\.js' | head -1)"
  else
    echo "alias already points at this deployment"
  fi
fi

echo "result: $STATE"
