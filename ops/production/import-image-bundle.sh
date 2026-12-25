#!/usr/bin/env bash
# Verify and load an explicitly transferred private image bundle. Does not start anything.
set -euo pipefail
umask 077
[[ $# == 1 && $1 == /* && -d $1 && ! -L $1 ]] || { echo 'Absolute local bundle directory required.' >&2; exit 2; }
dir=$1
source_lock=$(realpath -e -- "$(dirname -- "$0")/production-image-lock.json")
[[ -z ${DOCKER_HOST:-} || ${DOCKER_HOST:-} == unix:* ]] || { echo 'Remote Docker rejected.' >&2; exit 2; }
ctx=$(docker context show); [[ $(docker context inspect "$ctx" --format '{{.Endpoints.docker.Host}}') == unix:* ]] || exit 2
[[ $(uname -m) == x86_64 && $(docker info --format '{{.OSType}}/{{.Architecture}}') =~ ^linux/(x86_64|amd64)$ ]] || { echo 'Linux x86_64 Docker host required.' >&2;exit 2; }
cd -- "$dir"
for f in stack.tar images.lock.json SHA256SUMS; do [[ -f $f && ! -L $f ]] || exit 2;done
[[ $(wc -l < SHA256SUMS) -eq 2 ]] && grep -Eq '^[a-f0-9]{64}  stack\.tar$' SHA256SUMS && grep -Eq '^[a-f0-9]{64}  images\.lock\.json$' SHA256SUMS || { echo 'Malformed fixed-file manifest.' >&2;exit 2; }
sha256sum -c SHA256SUMS
cmp -s images.lock.json "$source_lock" || { echo "Bundle image lock differs from checked source lock." >&2;exit 2; }
command -v jq >/dev/null
jq -e '.images | keys == ["db","edge","web"]' images.lock.json >/dev/null
docker load -i stack.tar
for svc in web db edge;do
 tag=$(jq -er --arg s "$svc" '.images[$s].tag' images.lock.json)
 expected=$(jq -er --arg s "$svc" '.images[$s].id' images.lock.json)
 [[ $tag =~ ^krasnodar-[A-Za-z0-9._:/-]+$ && $expected =~ ^sha256:[a-f0-9]{64}$ ]] || exit 2
 [[ $(docker image inspect "$tag" --format '{{.Id}}') == "$expected" ]] || { echo 'Exact image digest mismatch.' >&2;exit 2; }
done
echo 'Images verified and loaded locally. No container or public listener started.'
