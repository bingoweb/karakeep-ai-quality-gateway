#!/usr/bin/env bash
set -euo pipefail

export SYSTEMD_PAGER=cat
export PAGER=cat

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
GATEWAY_PROJECT="${GATEWAY_COMPOSE_PROJECT:-karakeep-ai-quality-gateway}"
KARAKEEP_PROJECT="${KARAKEEP_COMPOSE_PROJECT:-karakeep}"
GATEWAY_SERVICE="${GATEWAY_COMPOSE_SERVICE:-gateway}"
KARAKEEP_WEB_SERVICE="${KARAKEEP_WEB_SERVICE:-web}"
EXPECTED_MODEL="${EXPECTED_TEXT_MODEL:-}"

container_for() {
  local project="$1" service="$2"
  docker ps -q \
    --filter "label=com.docker.compose.project=$project" \
    --filter "label=com.docker.compose.service=$service" | head -n 1
}

GW_ID="$(container_for "$GATEWAY_PROJECT" "$GATEWAY_SERVICE")"
WEB_ID="$(container_for "$KARAKEEP_PROJECT" "$KARAKEEP_WEB_SERVICE")"

if [[ -z "$GW_ID" || -z "$WEB_ID" ]]; then
  echo "Unable to find gateway or Karakeep web container." >&2
  echo "Override GATEWAY_COMPOSE_PROJECT/KARAKEEP_COMPOSE_PROJECT if necessary." >&2
  exit 1
fi

echo "== Compose independence =="
echo "karakeep_project=$KARAKEEP_PROJECT"
echo "gateway_project=$GATEWAY_PROJECT"
[[ "$KARAKEEP_PROJECT" != "$GATEWAY_PROJECT" ]]

echo "== Shared networks =="
mapfile -t gw_networks < <(docker inspect -f '{{range $k,$v := .NetworkSettings.Networks}}{{$k}}{{println}}{{end}}' "$GW_ID" | sort)
mapfile -t web_networks < <(docker inspect -f '{{range $k,$v := .NetworkSettings.Networks}}{{$k}}{{println}}{{end}}' "$WEB_ID" | sort)
printf 'gateway: %s\n' "${gw_networks[*]}"
printf 'karakeep: %s\n' "${web_networks[*]}"
if ! comm -12 <(printf '%s\n' "${gw_networks[@]}") <(printf '%s\n' "${web_networks[@]}") | grep -q .; then
  echo "No shared Docker network." >&2
  exit 1
fi

echo "== Gateway health =="
docker exec -i "$GW_ID" python3 -B - <<'PY'
import json, urllib.request
with urllib.request.urlopen("http://127.0.0.1:8000/health", timeout=10) as r:
    body = json.loads(r.read().decode())
print(json.dumps(body, ensure_ascii=False))
assert r.status == 200
assert body.get("status") == "ok"
PY

if [[ -n "$EXPECTED_MODEL" ]]; then
  actual_model="$(docker exec "$GW_ID" python3 - <<'PY'
import json, urllib.request
with urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=10) as r:
    print(json.loads(r.read()).get('model',''))
PY
)"
  [[ "$actual_model" == "$EXPECTED_MODEL" ]] || {
    echo "Model mismatch: $actual_model" >&2; exit 1;
  }
fi

echo "== Persistent release-layer audit =="
tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT
docker diff "$WEB_ID" > "$tmp/all"
docker inspect "$WEB_ID" -f '{{range .Mounts}}{{println .Destination}}{{end}}' \
  | sed '/^$/d' > "$tmp/mounts"
python3 - "$tmp/all" "$tmp/mounts" <<'PY'
import sys
from pathlib import Path
changes=Path(sys.argv[1]).read_text().splitlines()
mounts=[x.rstrip('/') or '/' for x in Path(sys.argv[2]).read_text().splitlines() if x]
runtime=('/run','/tmp','/var/run','/dev','/proc','/sys')
def under(path, root): return root=='/' or path==root or path.startswith(root+'/')
suspicious=[]
for line in changes:
    parts=line.split(maxsplit=1)
    if len(parts)!=2:
        suspicious.append(line); continue
    path=parts[1]
    if any(under(path,r) for r in runtime) or any(under(path,m) for m in mounts):
        continue
    suspicious.append(line)
if suspicious:
    print('\n'.join(suspicious))
    raise SystemExit('Suspicious persistent container changes found')
print('release_container_patch=none')
PY

echo "== Unit tests =="
(cd "$ROOT" && python3 -B -m unittest discover -s tests -p 'test_*.py' -v)

echo "post_update_check=success"
