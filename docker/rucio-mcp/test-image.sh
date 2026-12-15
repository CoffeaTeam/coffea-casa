#!/usr/bin/env bash
# Smoke test for the rucio-mcp image: run by .github/workflows/rucio-mcp-image.yaml,
# and locally with
#   docker build --platform linux/amd64 -t rucio-mcp:test docker/rucio-mcp
#   docker/rucio-mcp/test-image.sh rucio-mcp:test
#
# Checks, in the image:
#   1. TLS to CMS Rucio works with the image's grid CAs (X509_CERT_DIR), for
#      both rucio-mcp's own calls and the Rucio client (requests).
#   2. The server starts as it runs in the cluster (non-root, read-only root
#      filesystem, no capabilities) in hosted OIDC mode, answers /healthz and
#      advertises CIMD client registration.
#   3. With --read-only it serves no tool that changes Rucio state.
set -euo pipefail

image="${1:?usage: $0 <image>}"
name="rucio-mcp-test-$$"
port=19000

cleanup() { docker rm -f "$name" >/dev/null 2>&1 || true; }
trap cleanup EXIT

echo "== 1. TLS to CMS Rucio with the image's CAs"
docker run --rm --entrypoint python "$image" -c '
import os, ssl, urllib.request, requests
ctx = ssl.create_default_context(capath=os.environ["X509_CERT_DIR"])
for url in ("https://cms-rucio.cern.ch/ping", "https://cms-rucio-auth.cern.ch/ping"):
    with urllib.request.urlopen(url, context=ctx, timeout=30) as r:
        assert r.status == 200, (url, r.status)
        print(url, r.status)
r = requests.get("https://cms-rucio.cern.ch/ping", verify=os.environ["X509_CERT_DIR"], timeout=30)
r.raise_for_status()
print("requests (Rucio client path):", r.status_code)
'

echo "== 2. Server starts locked down, in hosted OIDC mode"
docker run -d --name "$name" --read-only --tmpfs /tmp --cap-drop ALL \
  --security-opt no-new-privileges -p "${port}:9000" "$image" \
  serve --transport http --host 0.0.0.0 --port 9000 --site cms --read-only \
  --resource-url https://rucio-mcp.example.org >/dev/null
for _ in $(seq 1 60); do
  curl -fs "localhost:${port}/healthz" >/dev/null && break
  sleep 1
done
curl -fsS "localhost:${port}/healthz"; echo
curl -fsS "localhost:${port}/site/cms/.well-known/oauth-authorization-server" \
  | python3 -c 'import json, sys; d = json.load(sys.stdin); assert d["client_id_metadata_document_supported"] is True, d; print("CIMD supported, issuer", d["issuer"])'

echo "== 3. No write tools with --read-only"
headers=(-H 'Content-Type: application/json' -H 'Accept: application/json, text/event-stream' -H 'Authorization: Bearer test')
url="localhost:${port}/site/cms/"
sid=$(curl -fsS -i -X POST "$url" "${headers[@]}" \
  -d '{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-06-18","capabilities":{},"clientInfo":{"name":"test","version":"1"}}}' \
  | tr -d '\r' | awk 'tolower($1) == "mcp-session-id:" {print $2}')
curl -fsS -X POST "$url" "${headers[@]}" -H "mcp-session-id: $sid" \
  -d '{"jsonrpc":"2.0","method":"notifications/initialized"}' >/dev/null
curl -fsS -X POST "$url" "${headers[@]}" -H "mcp-session-id: $sid" \
  -d '{"jsonrpc":"2.0","id":2,"method":"tools/list"}' \
  | sed -n 's/^data: //p' | python3 -c '
import json, sys
tools = [t["name"] for t in json.load(sys.stdin)["result"]["tools"]]
writes = [n for n in tools if n.split("_", 1)[1].split("_")[0] in ("add", "delete", "update", "reduce", "move", "approve", "deny")]
assert tools and not writes, writes
print(len(tools), "tools, none of them change Rucio state")
'
echo "OK"
