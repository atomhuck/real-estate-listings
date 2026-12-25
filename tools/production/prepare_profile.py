"""Render private deployment configuration only. No start, DNS, HTTP or SMTP actions."""
from pathlib import Path
import argparse,ipaddress,json,os,re,ssl,stat,time,urllib.parse,subprocess,base64
ROOT=Path(__file__).resolve().parents[2]
ALLOWED={"public_origin","bind_address","http_port","https_port","project","web_image","smtp_host","smtp_port","smtp_tls_mode","mail_mode","mail_delivery_approval","external_listener_approval","data_subnet","frontend_subnet","ingress_subnet","smtp_egress_subnet"}
REQUIRED=ALLOWED-{"mail_delivery_approval","external_listener_approval"}
SECRET_NAMES=("root","migrator","app","smtp_username","smtp_password","mail_from","mail_to","edge_token","tls_cert","tls_key")
PRIVATE_RANGES=[ipaddress.ip_network(x) for x in ("10.0.0.0/8","172.16.0.0/12","192.168.0.0/16")]
def req(ok,reason):
 if not ok:raise ValueError(reason)
def windows_private(paths):
 if os.name!="nt":return
 # ACL inspection only; no values, identities or paths printed by the child process.
 payload=base64.b64encode(json.dumps([str(x) for x in paths]).encode("utf-8")).decode("ascii")
 script="$ErrorActionPreference='Stop'; $paths=ConvertFrom-Json ([Text.Encoding]::UTF8.GetString([Convert]::FromBase64String('"+payload+"'))); $bad=$false; foreach($p in $paths){foreach($r in (Get-Acl -LiteralPath $p).Access){try{$sid=$r.IdentityReference.Translate([Security.Principal.SecurityIdentifier]).Value}catch{$bad=$true;continue};if($r.AccessControlType -eq 'Allow' -and $sid -in @('S-1-1-0','S-1-5-11','S-1-5-32-545','S-1-5-32-546')){$bad=$true}}};if($bad){exit 9}"
 r=subprocess.run(["pwsh","-NoProfile","-NonInteractive","-EncodedCommand",base64.b64encode(script.encode("utf-16le")).decode("ascii")],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
 req(r.returncode==0,"Private deployment Windows ACL check failed")
def secure_file(base,name,max_size,private=True):
 p=base/name;req(p.is_file() and not p.is_symlink() and p.resolve().is_relative_to(base.resolve()),"Missing/unsafe deployment file: "+name)
 req(0<p.stat().st_size<=max_size,"Invalid deployment file size: "+name)
 if os.name!="nt" and private:req(not(p.stat().st_mode & 0o037),"Secret file accessible to other users: "+name)
 return p
def dns_name(host,fixture=False):
 req(isinstance(host,str) and len(host)<=253 and host==host.lower() and re.fullmatch(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?(?:\.[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?)+",host),"Invalid DNS hostname")
 reserved=host.endswith((".invalid",".test",".localhost",".local",".example")) or host in ("example.com","example.org","example.net")
 req(host.split(".")[-1][0].isalpha(),"Invalid DNS top-level label");req((host.endswith(".invalid") if fixture else not reserved),"Reserved public hostname")
 return host
def address(s,fixture):
 req(re.fullmatch(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,63}",s or "") and len(s)<=254 and ".." not in s,"Invalid single configured mail address")
 dns_name(s.split("@",1)[1].lower(),fixture)
 return s
def subnet(s):
 n=ipaddress.ip_network(s,strict=True);req(n.version==4 and 24<=n.prefixlen<=28 and any(n.subnet_of(r) for r in PRIVATE_RANGES),"Dedicated RFC1918 IPv4 /24..28 subnet required")
 return n
def dotenv(k,v):
 v=str(v);req(not any(c in v for c in "\r\n$'\""),"Unsafe deployment environment value")
 return k+'="'+v+'"\n'
def write_private(p,content):
 tmp=p.with_suffix(p.suffix+".tmp");tmp.write_text(content,encoding="utf-8")
 if os.name!="nt":tmp.chmod(0o600)
 os.replace(tmp,p)
def main():
 ap=argparse.ArgumentParser();ap.add_argument("--deployment-dir",type=Path,required=True);ap.add_argument("--synthetic-test",action="store_true");a=ap.parse_args()
 d=a.deployment_dir
 req(d.is_absolute() and d.is_dir() and not d.is_symlink(),"Absolute private deployment directory required")
 d=d.resolve();req(not d.is_relative_to(ROOT.resolve()) and "onedrive" not in str(d).lower() and not any((p/".git").exists() for p in (d,*d.parents)),"Deployment must remain outside source/Git/OneDrive")
 if os.name!="nt":req(not d.stat().st_mode&0o077,"Private deployment directory mode required")
 cfg=json.loads(secure_file(d,"production-config.json",8192).read_text("utf-8-sig"))
 req(set(cfg)<=ALLOWED and REQUIRED<=set(cfg),"Unexpected/missing production config fields")
 origin=urllib.parse.urlsplit(cfg["public_origin"]);host=dns_name(origin.hostname or "",a.synthetic_test)
 req(origin.scheme=="https" and origin.username is None and origin.password is None and not origin.path and not origin.fragment and not origin.query,"Exact HTTPS origin required")
 hp=int(cfg["http_port"]);sp=int(cfg["https_port"])
 req(1<=hp<=65535 and 1<=sp<=65535 and hp!=sp,"Distinct listener ports required")
 bind=ipaddress.ip_address(cfg["bind_address"]);req(bind.version==4,"Explicit IPv4 listener required")
 if a.synthetic_test:
  req(bind.is_loopback and 18000<=hp<=18999 and 18000<=sp<=18999 and origin.port==sp,"Fixture requires local dedicated high ports and exact HTTPS authority")
  req(cfg["public_origin"]=="https://"+host+":"+str(sp),"Fixture canonical syntax mismatch")
  req(re.fullmatch(r"krasnodar-production-test-[a-z0-9][a-z0-9-]{5,31}",cfg["project"]),"Fixture project name required")
 else:
  req(origin.port is None and cfg["public_origin"]=="https://"+host,"Canonical production HTTPS origin uses standard port 443")
  if bind.is_loopback:
   req(str(bind)=="127.0.0.1" and hp>=1024 and sp>=1024 and cfg.get("external_listener_approval")=="explicit-loopback-proxy-approved","Explicit loopback reverse-proxy preparation approval and high ports required")
  else:
   req(hp==80 and sp==443 and cfg.get("external_listener_approval")=="explicit-external-listener-approved","Explicit separate listener approval and 80/443 required to prepare direct public binding")
  req(re.fullmatch(r"krasnodar-production-[a-z0-9][a-z0-9-]{5,48}",cfg["project"]) and "test-" not in cfg["project"],"Unique production project name required")
 req(re.fullmatch(r"krasnodar-estate-app:production[-a-z0-9.]{3,48}",cfg["web_image"]),"Explicit local production image tag required")
 tls=cfg["smtp_tls_mode"];mp=int(cfg["smtp_port"]);req((tls,mp) in (("starttls",587),("implicit",465)),"SMTP TLS must be required STARTTLS:587 or implicit TLS:465")
 if a.synthetic_test:req(cfg["smtp_host"]=="tlsmail" and tls=="starttls","Fixture uses isolated fake STARTTLS only")
 else:dns_name(cfg["smtp_host"])
 mm=cfg["mail_mode"];req(mm in ("quarantine","deliver"),"Invalid mail mode")
 approval=cfg.get("mail_delivery_approval","")
 req((mm=="quarantine" and approval=="") or (mm=="deliver" and approval=="explicit-mail-delivery-approved"),"Separate explicit delivery approval is required")
 nets={x:subnet(cfg[x]) for x in ("data_subnet","frontend_subnet","ingress_subnet","smtp_egress_subnet")}
 for i,x in enumerate(nets.values()):
  req(all(not x.overlaps(y) for y in list(nets.values())[:i]),"Production networks may not overlap")
 edge=str(nets["frontend_subnet"].network_address+2)
 sec=d/"secrets";req(sec.is_dir() and not sec.is_symlink(),"Private secret directory required")
 paths={k:secure_file(sec,k,65536 if k in ("tls_cert","tls_key") else 2048,private=k!="tls_cert") for k in SECRET_NAMES}
 windows_private([d,sec]+[paths[k] for k in SECRET_NAMES if k!="tls_cert"])
 for k in ("root","migrator","app"):
  v=paths[k].read_text("utf-8-sig").strip();req(len(v)>=24 and not any(c in v for c in "\r\n\x00"),"Database secret fails validation")
 for k in ("smtp_username","smtp_password"):
  v=paths[k].read_text("utf-8-sig").strip();req((1 if k=="smtp_username" else 8)<=len(v)<=(254 if k=="smtp_username" else 512) and not any(c in v for c in "\r\n\x00"),"SMTP secret fails validation")
 address(paths["mail_from"].read_text("utf-8-sig").strip(),a.synthetic_test);address(paths["mail_to"].read_text("utf-8-sig").strip(),a.synthetic_test)
 token=paths["edge_token"].read_text("utf-8-sig").strip();req(re.fullmatch(r"[A-Fa-f0-9]{64}",token),"Edge trust token must be 256-bit hex")
 context=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER);context.load_cert_chain(str(paths["tls_cert"]),str(paths["tls_key"]))
 cert=ssl._ssl._test_decode_cert(str(paths["tls_cert"]))
 def covers(n):
  return n==host or n.startswith("*.") and host.endswith(n[1:]) and host.count(".")==n.count(".")
 req(any(t=="DNS" and covers(n.lower()) for t,n in cert.get("subjectAltName",[])),"TLS certificate SAN does not cover configured host")
 now=time.time();req(ssl.cert_time_to_seconds(cert["notBefore"])<now<ssl.cert_time_to_seconds(cert["notAfter"]),"TLS certificate is not currently valid")
 brand=d/"branding";req(brand.is_dir() and not brand.is_symlink() and (brand/"public").is_dir() and not (brand/"public").is_symlink(),"Run production branding preparation first")
 secure_file(brand,"branding.properties",8192,False);secure_file(brand,"map-edge.conf",32768,False)
 authority=host+(":"+str(sp) if a.synthetic_test else "")
 vals={"@PUBLIC_HOST@":host,"@PUBLIC_ORIGIN@":cfg["public_origin"],"@HTTP_HOSTNAME@":host,"@HTTP_AUTHORITY@":host+":"+str(hp if a.synthetic_test else 80),"@HTTPS_HOSTNAME@":host,"@HTTPS_ACCEPT_AUTHORITY@":host+":"+str(sp if a.synthetic_test else 443),"@HTTPS_AUTHORITY@":authority,"@HTTPS_CANONICAL_PORT@":str(sp if a.synthetic_test else 443),"@EDGE_TOKEN@":token}
 text=(ROOT/"ops/edge/production-nginx.conf.template").read_text("utf-8")
 for k,v in vals.items():text=text.replace(k,v)
 req(not re.search(r"@[A-Z_]+@",text),"Unresolved edge replacement")
 write_private(d/"edge.conf",text)
 env={"PROD_PROJECT":cfg["project"],"PROD_DEPLOY_DIR":d.as_posix(),"PROD_WEB_IMAGE":cfg["web_image"],"PROD_PUBLIC_ORIGIN":cfg["public_origin"],"PROD_BIND_ADDRESS":str(bind),"PROD_HTTP_PORT":hp,"PROD_HTTPS_PORT":sp,"PROD_EDGE_ADDRESS":edge,"PROD_DATA_SUBNET":str(nets["data_subnet"]),"PROD_FRONTEND_SUBNET":str(nets["frontend_subnet"]),"PROD_FRONTEND_DYNAMIC_RANGE":str(list(nets["frontend_subnet"].subnets(new_prefix=nets["frontend_subnet"].prefixlen+1))[-1]),"PROD_INGRESS_SUBNET":str(nets["ingress_subnet"]),"PROD_SMTP_EGRESS_SUBNET":str(nets["smtp_egress_subnet"]),"PROD_SMTP_HOST":cfg["smtp_host"],"PROD_SMTP_PORT":mp,"PROD_SMTP_TLS_MODE":tls,"PROD_MAIL_STARTTLS_ENABLED":str(tls=="starttls").lower(),"PROD_MAIL_IMPLICIT_ENABLED":str(tls=="implicit").lower(),"PROD_MAIL_MODE":mm,"PROD_MAIL_DELIVERY_APPROVED":approval,"PROD_LOCAL_FIXTURE":"explicit-local-fixture" if a.synthetic_test else ""}
 write_private(d/"runtime.env","".join(dotenv(k,v) for k,v in env.items()))
 write_private(d/"prepared.json",json.dumps({"prepared_only":True,"fixture":a.synthetic_test,"mail_mode":mm,"smtp_tls_mode":tls,"public_listener_explicit":not a.synthetic_test and not bind.is_loopback,"listener_mode":"synthetic-test" if a.synthetic_test else "loopback-proxy" if bind.is_loopback else "direct-public","network_subnets_validated":True,"tls_cert_key_match":True,"tls_san_and_validity_checked":True,"no_network_actions":True},indent=2))
 print("PASS private configuration rendered; no start, external listener, DNS or SMTP action performed.")
if __name__=="__main__":
 try:main()
 except (ValueError,OSError,ssl.SSLError) as e:
  # Values from owner config are never printed. Controlled validation messages only.
  if type(e) is ValueError and str(e).startswith(("Invalid ","Dedicated ","Exact ","Fixture ","Explicit ","Reserved ","Missing/","Secret ","Private ","Production ","Expected ","Unexpected/","Distinct ","Absolute ","Network ","SMTP TLS","Separate ","Edge trust","TLS certificate","Unresolved ","Run production","Canonical ","Unique ","Deployment ","Unsafe ")):
   print("Preparation refused:",str(e))
  else:print("Preparation refused:",type(e).__name__)
  raise SystemExit(2)
