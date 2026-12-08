#!/usr/bin/env bash
# Run Codex CLI of the #101 stand in its container, on an OpenAI-compatible model server of your own (Responses API).
#   MODEL_URL   the server's base, e.g. http://<host>:8000 (required)
#   MODEL_KEY   its API key (required; never printed)
#   SLOT        optional command prefix that holds a slot of that server while Codex runs (e.g. a flock wrapper)
#   HTTPS_PROXY passed on when set (the ChatGPT login of `codex login` may need it); the model server, the stand's chat
#               and localhost go around it (NO_PROXY adds to that list)
#   STAND       the stand's state: CODEX_HOME, the bridge's config and state (default /tmp/aimost-codex-stand)
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd); repo=$(cd "$here/../../.." && pwd)
: "${MODEL_URL:?set MODEL_URL}" "${MODEL_KEY:?set MODEL_KEY}"
host=$(python3 -c 'import sys,urllib.parse;print(urllib.parse.urlparse(sys.argv[1]).hostname)' "$MODEL_URL")
NOPROXY="127.0.0.1,localhost,$host${NO_PROXY:+,$NO_PROXY}"
STAND=${STAND:-/tmp/aimost-codex-stand}; mkdir -p "$STAND"/{codex,config,state,work,home}
MODEL=$(curl -s -m4 --noproxy '*' -H "Authorization: Bearer $MODEL_KEY" "$MODEL_URL/v1/models" \
        | python3 -c 'import json,sys;print(json.load(sys.stdin)["data"][0]["id"])')
cat > "$STAND/codex/config.toml" <<TOML
model_provider = "stand"
model = "$MODEL"
model_reasoning_effort = "low"
model_context_window = 200000
[model_providers.stand]
name = "stand"
base_url = "$MODEL_URL/v1"
wire_api = "responses"
env_key = "LLM_API_KEY"
TOML
# Codex's own sandbox (bubblewrap) does not start in this container: the container is the boundary, run with
# -s danger-full-access inside it.
run=(docker run --rm ${TTY:+-it} --network host --user "$(id -u):$(id -g)" -e HOME=/stand/home
     -e LLM_API_KEY="$MODEL_KEY" -e HTTPS_PROXY="${HTTPS_PROXY:-}" -e HTTP_PROXY="${HTTP_PROXY:-}"
     -e NO_PROXY="$NOPROXY" -e no_proxy="$NOPROXY"
     -v "$repo":/ai-most:ro -v "$STAND":/stand -v "$STAND/work":/work aimost-codex-stand:${CODEX_VERSION:-0.174.0})
exec ${SLOT:-} "${run[@]}" "$@"
