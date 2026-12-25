#!/usr/bin/env bash
# Runs only in a closed throw-away test container with mocked local Docker/jq.
set -euo pipefail
d=$(mktemp -d);trap 'rm -rf -- "$d"' EXIT
mkdir -p "$d/bin" "$d/deploy/secrets"
printf '%s' 'synthetic-db-secret-not-production' >"$d/deploy/secrets/app"
chmod 440 "$d/deploy/secrets/app";touch "$d/deploy/runtime.env"
export MOCK_IMAGE="sha256:$(printf 'a%.0s' {1..64})"
export MOCK_PASS='synthetic-owner-fixture-only-567890'
export MOCK_LEDGER="$d/called"
cat >"$d/bin/docker" <<'MOCK'
#!/bin/bash
set -eu
case "$1:$2" in
 context:show) echo default;;
 context:inspect) echo unix:///var/run/docker.sock;;
 image:inspect)
  if [[ "$*" == *Config.User* ]];then echo 10001:10001;else echo "$MOCK_IMAGE";fi;;
 ps:-q) echo 123456789abc;;
 inspect:123456789abc) echo '[{"Config":{"Labels":{"com.docker.compose.project":"krasnodar-production-test","com.docker.compose.service":"db"}},"HostConfig":{"PortBindings":{}},"NetworkSettings":{"Networks":{"fixture_data":{}}}}]';;
 network:inspect) echo '[{"Internal":true,"Labels":{"com.docker.compose.project":"krasnodar-production-test"}}]';;
 run:--pull)
  for arg in "$@";do [[ "$arg" != *"$MOCK_PASS"* ]]||exit 91;done
  read -r a;read -r b;read -r p
  [[ "$a" == NEW-OWNER && "$b" == synthetic-owner && "$p" == "$MOCK_PASS" ]]||exit 92
  printf 'called' >"$MOCK_LEDGER";echo 'Synthetic mock owner entrypoint reached.';;
 *) exit 93;;
esac
MOCK
cat >"$d/bin/jq" <<'MOCK'
#!/bin/bash
set -eu
cat >/dev/null
if [[ "$1" == -r ]];then echo fixture_data;exit 0;fi
[[ ${MOCK_CASE:-} != published ]]||exit 1
exit 0
MOCK
chmod 700 "$d/bin/docker" "$d/bin/jq"
export PATH="$d/bin:$PATH"
wrapper=/src/provision-owner.sh
good() { printf '%s\n' 'NEW-OWNER krasnodar-production-test' synthetic-owner "$MOCK_PASS" "$MOCK_PASS" | bash "$wrapper" krasnodar-production-test "$d/deploy" "$MOCK_IMAGE"; }
bad() { if "$@" >"$d/failure" 2>&1;then echo 'Unexpected success of wrapper negative test' >&2;exit 1;fi; [[ ! -e "$MOCK_LEDGER" ]]; }
bad bash "$wrapper" unrelated-project "$d/deploy" "$MOCK_IMAGE"
bad env DOCKER_HOST=tcp://invalid.test:2375 bash "$wrapper" krasnodar-production-test "$d/deploy" "$MOCK_IMAGE"
bad env MOCK_CASE=published bash "$wrapper" krasnodar-production-test "$d/deploy" "$MOCK_IMAGE"
chmod 644 "$d/deploy/secrets/app";bad bash "$wrapper" krasnodar-production-test "$d/deploy" "$MOCK_IMAGE";chmod 440 "$d/deploy/secrets/app"
if printf '%s\n' 'NEW-OWNER krasnodar-production-test' synthetic-owner "$MOCK_PASS" 'different-synthetic-fixture-password' | bash "$wrapper" krasnodar-production-test "$d/deploy" "$MOCK_IMAGE" >/dev/null 2>&1;then exit 1;fi
[[ ! -e "$MOCK_LEDGER" ]]
good
[[ -f "$MOCK_LEDGER" ]]
printf '%s\n' 'PASS: Linux wrapper syntax/argument, remote target, published DB mock, unsafe modes, mismatched password, and stdin-only delivery to mocked Docker entrypoint.'
