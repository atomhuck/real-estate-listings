from pathlib import Path
import subprocess,json,sys
d=Path(sys.argv[1]);authority="estate-test.invalid:18571";origin="https://"+authority
cmd=["docker","compose","--env-file",str(d/"runtime.env"),"-f","compose.production.yaml","-f","compose.production-test.yaml"]
script="token=$(awk '/proxy_set_header X-Estate-Edge-Token/{print $3;exit}' /etc/nginx/nginx.conf | tr -d ';\\r\\n'); [ -n \"$token\" ] && printf 'header = \"X-Estate-Edge-Token: %s\"\\nheader = \"Host: "+authority+"\"\\nheader = \"X-Forwarded-Proto: https\"\\nheader = \"X-Forwarded-Port: 18571\"\\n' \"$token\" | curl --config - --silent --show-error --dump-header - --output /dev/null http://web:8080/admin/ | grep -Ei '^(HTTP/|Location:)'"
upstream=subprocess.check_output(cmd+["exec","-T","edge","sh","-c",script],text=True,encoding="utf8")
lines=upstream.splitlines();assert any("302" in line for line in lines if line.startswith("HTTP/"))
location=next((line.split(":",1)[1].strip() for line in lines if line.lower().startswith("location:")),"")
assert location==origin+"/login" or location=="/login"
p=Path("reports/production-quarantine-acceptance.json");r=json.loads(p.read_text());r["backend_trusted_edge_redirect_https_or_relative"]=True;p.write_text(json.dumps(r,indent=2))
print("PASS direct trusted edge to backend auth redirect secure/relative before proxy rewrite; no credentials printed.")
