#!/bin/bash
# Runs the official Gateway API tests, version 1.7.1, against target/nekyia: the core of HTTPRoute
# and passing on TLS. They need git, Go, Python 3 and k3s, and are not a part of Nekyia.
#
# Use: tools/conformance.sh RESULT_FILE [TEST_NAME]
#
# Only for a throwaway machine, as root, with a k3s that has no Traefik. The tests make their own
# Gateways with their own names, so the boundary allows every name here. Nothing else does that.
set -euo pipefail
cd "$(dirname "$0")/.."

COMMIT=1f723f2ee5474d6d375cecabe132415ed3ad0bef
RESULT=$(realpath "$1")
ONLY=${2:-}
WORK=$(mktemp -d)
PIDS=()
stop() {
    for pid in "${PIDS[@]}"; do kill -TERM "$pid" 2> /dev/null || true; done
    wait || true
    echo "Everything is in $WORK"
}
trap stop EXIT
export KUBECONFIG=/etc/rancher/k3s/k3s.yaml

git init -q "$WORK/api"
git -C "$WORK/api" fetch -q --depth 1 https://github.com/kubernetes-sigs/gateway-api "$COMMIT"
git -C "$WORK/api" checkout -q FETCH_HEAD
# Go compares every package with the checksums in the tests' own go.sum.
(cd "$WORK/api/conformance" && GOTOOLCHAIN=local GOWORK=off go test -mod=readonly -p 2 -c -o "$WORK/conformance.test" .)
k3s kubectl apply --server-side --force-conflicts -f "$WORK/api/config/crd/standard" > /dev/null

mkdir -m 0700 "$WORK/data" "$WORK/routes" "$WORK/certificates"
{
    echo "apiVersion: gateway.networking.k8s.io/v1"
    echo "kind: Gateway"
    echo "metadata: {name: nekyia}"
    echo "spec:"
    echo "  gatewayClassName: nekyia"
    echo "  listeners:"
    for port in 80 443 8080 8443; do
        echo "  - {name: http-$port, port: $port, protocol: HTTP}"
        echo "  - {name: https-$port, port: $port, protocol: HTTPS, tls: {certificateRefs: [{name: any}]}}"
        echo "  - {name: tls-$port, port: $port, protocol: TLS, tls: {mode: Passthrough}}"
    done
} > "$WORK/data/gateway.yaml"

addresses=()
for i in $(seq 60); do addresses+=(--gateway-address "127.0.1.$i"); done
target/nekyia serve --data "$WORK/data" --routes "$WORK/routes" --certificates "$WORK/certificates" \
    --listen 127.0.0.1 --socket "$WORK/socket" "${addresses[@]}" > "$WORK/log" 2>&1 &
PIDS+=($!)
for _ in $(seq 100); do [ -S "$WORK/socket" ] && break; sleep 0.1; done
confirm=$(target/nekyia connect --json --socket "$WORK/socket" | python3 -c 'import json, sys; print(json.load(sys.stdin)["confirm"])')
target/nekyia connect --socket "$WORK/socket" --confirm "$confirm"

# The tests ask the class which of them apply.
k3s kubectl wait --for=condition=Accepted gatewayclass/nekyia --timeout=60s

# Nekyia may not read Secrets, so something else has to bring certificates into its folder.
python3 tools/copy-certificates.py "$WORK/certificates" &
PIDS+=($!)

status=0
"$WORK/conformance.test" -test.v -test.run '^TestConformance$' -test.timeout 40m -gateway-class=nekyia \
    -conformance-profiles=GATEWAY-HTTP,GATEWAY-TLS ${ONLY:+-run-test="$ONLY"} -report-output="$RESULT" \
    -organization=numinosumworks -project=nekyia -url=https://github.com/numinosumworks/nekyia \
    -version="$(target/nekyia status --json --socket "$WORK/socket" | python3 -c 'import json, sys; print(json.load(sys.stdin)["version"])')" \
    -contact=https://github.com/numinosumworks/nekyia/issues > "$WORK/output" 2>&1 || status=$?
grep -E '^ *--- (PASS|FAIL|SKIP)' "$WORK/output" | grep -E '^ {0,4}---' || true
if [ "$status" -ne 0 ]; then
    grep -E 'Error:|Error Trace|FAIL|panic|timed out|expected' "$WORK/output" | tail -n 120 || true
    tail -n 60 "$WORK/log"
fi
[ -n "$ONLY" ] || python3 -I tools/conformance-result.py "$WORK/output"
exit "$status"
