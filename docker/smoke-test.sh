#!/usr/bin/env bash
# Start an image on an empty data folder and wait for it to be healthy.
# Usage: docker/smoke-test.sh IMAGE
set -euo pipefail

image=${1:?usage: smoke-test.sh IMAGE}
name="pritisk-smoke-$$"
data=$(mktemp -d)
# The image runs as uid 10001, which owns nothing on the runner.
chmod 0777 "$data"

cleanup() {
    docker rm -f "$name" >/dev/null 2>&1 || true
}
trap cleanup EXIT

fail() {
    echo "smoke test: $*" >&2
    docker logs "$name" >&2 || true
    exit 1
}

docker run -d --name "$name" -v "$data:/data" \
    -e PRITISK_SECRET_KEY=smoke-test-not-a-secret \
    -e PRITISK_ALLOWED_HOSTS=localhost \
    -e PRITISK_BEHIND_PROXY=1 \
    "$image" >/dev/null

status=starting
for _ in $(seq 60); do
    [[ $(docker inspect -f '{{.State.Running}}' "$name") == true ]] \
        || fail "the container exited"
    status=$(docker inspect -f '{{.State.Health.Status}}' "$name")
    [[ $status == healthy || $status == unhealthy ]] && break
    sleep 2
done
[[ $status == healthy ]] || fail "health is '$status'"

docker exec "$name" python manage.py releases
docker exec "$name" test -f /app/staticfiles/staticfiles.json \
    || fail "collectstatic did not run"
# The whole way in: HTTPS from a proxy, and a page with hashed file names.
docker exec "$name" python -c '
import re, urllib.request
def get(path):
    request = urllib.request.Request(
        "http://127.0.0.1:8000" + path,
        headers={"Host": "localhost", "X-Forwarded-Proto": "https"},
    )
    return urllib.request.urlopen(request, timeout=5).read().decode()
script = re.search(r"/static/pritisk/js/page\.[0-9a-f]+\.js", get("/login/"))
assert script, "no hashed script on the sign-in page"
assert re.search(r"confirm\.[0-9a-f]+\.js", get(script[0])), "import not hashed"
' || fail "the sign-in page is not right"
[[ -f $data/db.sqlite3 && -f $data/releases.json ]] \
    || fail "state was not written to /data"
echo "smoke test: $image is healthy"
