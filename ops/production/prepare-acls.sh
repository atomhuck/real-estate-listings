#!/bin/sh
# Linux operator utility for ONLY the explicit private deployment directory.
# No global changes, no volume operations, no service starts.
set -eu
[ "$#" -eq 2 ] || { echo 'Usage: prepare-acls.sh apply|check /absolute/private/deploy' >&2; exit 2; }
mode=$1
case "$mode" in apply|check) ;; *) exit 2;; esac
command -v setfacl >/dev/null && command -v getfacl >/dev/null || { echo 'Install trusted OS ACL utilities first (separate operator step).' >&2; exit 2; }
case "$2" in /*) ;; *) echo 'Absolute deployment path required' >&2; exit 2;; esac
[ ! -L "$2" ] || { echo 'Symlink deployment refused' >&2; exit 2; }
d=$(realpath -e -- "$2")
root=$(realpath -e -- "$(dirname -- "$0")/../..")
case "$d" in "$root"|"$root"/*) echo 'Private deployment must be outside source' >&2; exit 2;; esac
case "$d" in /|/etc|/var|/home|/root|/tmp|/usr|/opt) echo 'Refuse broad path' >&2; exit 2;; esac
[ -f "$d/production-config.json" ] && [ -f "$d/runtime.env" ] && [ -f "$d/edge.conf" ] || { echo 'Prepared deployment markers required' >&2; exit 2; }
p=$d
while [ "$p" != / ]; do [ ! -e "$p/.git" ] || { echo 'Git tree refused' >&2; exit 2; }; p=$(dirname -- "$p"); done
case "$d" in *OneDrive*|*onedrive*) echo 'OneDrive refused' >&2; exit 2;; esac
for x in "$d/secrets" "$d/branding" "$d/branding/public";do [ -d "$x" ] && [ ! -L "$x" ] || { echo 'Expected private directory missing' >&2; exit 2; }; done
# Fixed allowlist: each file has only required numeric container UID(s).
# Compose file-backed secrets are bind mounts; Compose uid/mode options are ignored by some implementations.
check_one(){
 file=$1;shift
 [ -f "$file" ] && [ ! -L "$file" ] || { echo 'Required non-symlink deployment file missing' >&2;exit 2; }
 if [ "$mode" = apply ]; then
  chmod 600 -- "$file"
  setfacl -b -- "$file"
  for uid in "$@"; do setfacl -m "u:$uid:r--" -- "$file"; done
  if [ "$#" -gt 0 ]; then setfacl -m 'm::r--,g::---,o::---' -- "$file"; fi
 fi
 acl=$(getfacl -c -p -n -- "$file")
 # Mask may be r-- because named read-only entries are intentional; no other users.
 echo "$acl" | grep -Eq '^other::---$' || { echo 'World permission refused' >&2;exit 2; }
 echo "$acl" | grep -Eq '^group::---$' || { echo 'Unexpected owning-group permission' >&2;exit 2; }
 if echo "$acl" | grep -Eq '^group:[0-9]+:';then echo 'Unexpected named group ACL' >&2;exit 2;fi
 for uid in "$@"; do
  echo "$acl" | grep -Eq "^user:$uid:r--(\\s*#effective:r--)?$" || { echo 'Expected service UID read ACL missing' >&2;exit 2; }
 done
 for named in $(echo "$acl" | sed -n 's/^user:\([0-9][0-9]*\):.*/\1/p');do
  allowed=0;for uid in "$@";do [ "$named" = "$uid" ] && allowed=1;done
  [ "$allowed" -eq 1 ] || { echo 'Unexpected named user ACL' >&2;exit 2; }
 done
 if [ "$#" -gt 0 ];then echo "$acl" | grep -Eq '^mask::r--$' || { echo 'Unexpected permissions mask' >&2;exit 2; };fi
}
if [ "$mode" = apply ];then chmod 700 -- "$d" "$d/secrets" "$d/branding";fi
# UID70 PostgreSQL init; UID10001 Java service/migrator; UID101 nginx worker.
check_one "$d/secrets/root" 70
check_one "$d/secrets/migrator" 70 10001
check_one "$d/secrets/app" 70 10001
for n in smtp_username smtp_password mail_from mail_to edge_token;do check_one "$d/secrets/$n" 10001;done
check_one "$d/secrets/tls_cert" 101
check_one "$d/secrets/tls_key" 101
check_one "$d/edge.conf" 101
check_one "$d/branding/branding.properties" 10001
check_one "$d/branding/map-edge.conf" 101
check_one "$d/runtime.env"
check_one "$d/production-config.json"
check_one "$d/owner-branding.json"
if [ -f "$d/secrets/mail_test_recipient" ];then check_one "$d/secrets/mail_test_recipient" 10001;fi
# Browser-public overlay is mounted as a directory; give nginx traversal + read,
# not arbitrary write. Restrict explicit known filenames; no globbing private files.
if [ "$mode" = apply ];then chmod 700 -- "$d/branding/public";setfacl -b -- "$d/branding/public";setfacl -m 'u:101:r-x,m::r-x,g::---,o::---' -- "$d/branding/public";fi
acl=$(getfacl -c -p -n -- "$d/branding/public")
echo "$acl"|grep -Eq '^user:101:r-x$' || { echo 'Viewer dir traversal ACL missing' >&2;exit 2; }
echo "$acl"|grep -Eq '^other::---$' || exit 2
for n in map-frame.html map-main.js map-frame.js ymaps-mock.js;do
 if [ -e "$d/branding/public/$n" ];then check_one "$d/branding/public/$n" 101;fi
done
# No private values or host paths printed.
echo 'PASS explicit deployment file ACLs; no service start or external action.'
