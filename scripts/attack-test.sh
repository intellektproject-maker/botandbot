#!/usr/bin/env bash
# Attacks a copy of the store on this computer with OWASP ZAP and Schemathesis. Takes about 20 minutes. Reports land in zap-report/.
# Needs Docker, uv, the PostgreSQL from docs/testing.md, and the test store on ports 8000 and 3000 (scripts/test-stack.sh and npm start).
# Only for our own systems: everything here points at 127.0.0.1.
set -euo pipefail
cd "$(dirname "$0")/.."; mkdir -p zap-report; chmod 777 zap-report
backend/.venv/bin/python tests/security/target.py 8001 shop_zap_test zap-report/owner.txt > zap-report/target.log 2>&1 & TARGET=$!
trap 'kill $TARGET 2>/dev/null; rm -f zap-report/owner.txt' EXIT
for _ in $(seq 60); do [ -s zap-report/owner.txt ] && break; sleep 1; done
{ read -r COOKIE; read -r TOKEN; } < zap-report/owner.txt
KEEP='logout|sign-out-everyone|change-password|privacy/erase|auth/sessions|2fa|admin/staff|auth/login|auth/csrf|admin/ai|google'
echo "1 of 3: generated requests to every API address"
uvx schemathesis run http://127.0.0.1:8001/api/v1/openapi.json -H "Cookie: $COOKIE" -H "X-CSRF-Token: $TOKEN" -c not_a_server_error --max-examples 20 --workers 4 --exclude-path-regex "$KEEP" --phases fuzzing,coverage | tee zap-report/schemathesis.txt || true
zap() { docker run --rm --network host -e COOKIE="$COOKIE" -e TOKEN="$TOKEN" -v "$PWD/zap-report:/zap/wrk:rw" -v "$PWD/tests/security:/plans:ro" zaproxy/zap-stable zap.sh -cmd -port "$1" -autorun "/plans/$2"; }
echo "2 of 3: ZAP on the API"; zap 18090 zap-api.yaml > zap-report/zap-api.log
echo "3 of 3: ZAP on the store"; zap 18091 zap-web.yaml > zap-report/zap-web.log
python3 - <<'P'
import json
for name in ("zap-api", "zap-web"):
    for site in json.load(open(f"zap-report/{name}.json"))["site"]:
        for a in sorted(site["alerts"], key=lambda a: -int(a["riskcode"])):
            print(name, a["riskdesc"], a["count"], a["name"], a["instances"][0]["uri"][:100])
P
