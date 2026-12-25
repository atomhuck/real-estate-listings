#!/usr/bin/env bash
# Offline local-Docker owner provisioning. Never run this against a remote Docker context.
set -euo pipefail
set +x
umask 077
export LC_ALL=C
fail() { printf '%s\n' "$1" >&2; exit 2; }
[[ $# == 3 ]] || fail 'Usage: provision-owner.sh <production-project> <absolute-deployment-dir> <exact-web-image-id>'
project=$1; deploy=$2; image=$3
[[ $project =~ ^krasnodar-production-[a-z0-9][a-z0-9-]{2,48}$ ]] || fail 'Invalid dedicated production project.'
[[ $deploy == /* && -d $deploy && ! -L $deploy ]] || fail 'Absolute non-symlink deployment directory required.'
[[ $image =~ ^sha256:[0-9a-f]{64}$ ]] || fail 'Exact imported local web image ID required, not a mutable tag.'
for tool in docker jq realpath stat; do command -v "$tool" >/dev/null || fail 'Required local tool missing.'; done
[[ -z ${DOCKER_HOST:-} || ${DOCKER_HOST:-} == unix:* ]] || fail 'Remote Docker is prohibited.'
ctx=$(docker context show) || fail 'Docker context unavailable.'
endpoint=$(docker context inspect "$ctx" --format '{{.Endpoints.docker.Host}}') || fail 'Docker context unavailable.'
[[ $endpoint == unix:* ]] || fail 'Local Unix Docker context required.'
deploy=$(realpath -e -- "$deploy")
[[ $deploy != / && $deploy != *','* && -f "$deploy/runtime.env" && ! -L "$deploy/runtime.env" ]] || fail 'Invalid prepared deployment directory.'
secret="$deploy/secrets/app"
[[ -f "$secret" && ! -L "$secret" ]] || fail 'Mounted application DB secret required.'
[[ $(realpath -e -- "$secret") == "$deploy/secrets/app" ]] || fail 'Secret path must remain inside deployment secrets.'
mode=$(stat -c '%a' -- "$secret")
[[ $mode =~ ^[0-7]{3,4}$ ]] || fail 'Unable to check secret permissions.'
# No world access, no group write/execute, no owner execute. The app image runs as UID/GID 10001.
perm=$((8#$mode))
(( (perm & 0137) == 0 && (perm & 0400) != 0 )) || fail 'Unsafe application DB secret permissions; use owner-only or controlled read group.'
actual=$(docker image inspect "$image" --format '{{.Id}}' 2>/dev/null) || fail 'Exact local web image is not available.'
[[ $actual == "$image" ]] || fail 'Web image mismatch.'
uid=$(docker image inspect "$image" --format '{{.Config.User}}')
[[ $uid == '10001:10001' ]] || fail 'Unexpected web image user.'
mapfile -t ids < <(docker ps -q --filter "label=com.docker.compose.project=$project" --filter 'label=com.docker.compose.service=db')
[[ ${#ids[@]} -eq 1 && ${ids[0]} =~ ^[a-f0-9]{12,64}$ ]] || fail 'Exactly one running local project DB required.'
db=${ids[0]}
# Never display docker inspect JSON: it may contain private configuration.
obj=$(docker inspect "$db")
jq -e --arg p "$project" --arg dbimage "sha256:0dcc9e43c1297c6a47915bf8f02a17485d7bd5915880d806f366f1c46784212e" 'length==1 and .[0].Image==$dbimage and .[0].Config.Labels["com.docker.compose.project"]==$p and .[0].Config.Labels["com.docker.compose.service"]=="db" and ((.[0].HostConfig.PortBindings // {}) | length==0) and (.[0].NetworkSettings.Networks | length==1)' <<<"$obj" >/dev/null || fail 'Unexpected or published database target.'
network=$(jq -r '.[0].NetworkSettings.Networks | keys[0]' <<<"$obj")
unset obj
[[ $network =~ ^[A-Za-z0-9_.-]+$ ]] || fail 'Invalid DB network name.'
net=$(docker network inspect "$network")
jq -e --arg p "$project" 'length==1 and .[0].Internal==true and .[0].Labels["com.docker.compose.project"]==$p' <<<"$net" >/dev/null || fail 'Dedicated internal database network required.'
unset net
printf '%s\n' 'This command creates one NEW owner only on an imported local database with inactive historical accounts.'
printf '%s\n' 'Historical accounts are not activated and their passwords are not recovered.'
read -r -p "Type NEW-OWNER $project to confirm: " answer
[[ $answer == "NEW-OWNER $project" ]] || fail 'Cancelled.'
read -r -p 'Choose a NEW ASCII login (3–64 characters): ' owner
[[ $owner =~ ^[A-Za-z][A-Za-z0-9._-]{2,63}$ ]] || fail 'Invalid new login.'
cleanup(){ unset pw again; }
trap cleanup EXIT
trap 'cleanup; exit 130' INT TERM
read -r -s -p 'Set a NEW password (24–64 UTF-8 bytes): ' pw; printf '\n'
read -r -s -p 'Repeat the new password: ' again; printf '\n'
[[ $pw == "$again" ]] || fail 'Passwords differ.'
[[ ${#pw} -ge 24 && ${#pw} -le 64 && $pw != *$'\r'* ]] || fail 'Password length must be 24–64 UTF-8 bytes; no line breaks.'
unset again
# printf is a shell builtin. Password is neither an external process argument nor a file/environment variable.
if ! printf '%s\n' NEW-OWNER "$owner" "$pw" | docker run --pull never --rm -i --read-only --cap-drop ALL --security-opt no-new-privileges --tmpfs /tmp --network "$network" --mount "type=bind,src=$secret,dst=/run/secrets/db_pass,readonly" --entrypoint java "$image" '-Dloader.main=ru.realestate.ProvisionNewOwner' -cp /app/app.jar org.springframework.boot.loader.launch.PropertiesLauncher; then
  fail 'Owner was not provisioned. No credentials were logged by this wrapper.'
fi
cleanup
