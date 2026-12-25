"""Synthetic-only production profile acceptance. No external network or real data.
Run quarantine stage before delivery stage; do not run against live or imported databases.
"""
from pathlib import Path
import json,sys,subprocess,re,ssl,socket,http.client,time,urllib.parse,os
from http.cookies import SimpleCookie
from bs4 import BeautifulSoup
ROOT=Path(__file__).resolve().parents[1]
assert len(sys.argv)==3 and sys.argv[2] in ("quarantine","deliver")
d=Path(sys.argv[1]).resolve();stage=sys.argv[2]
allowed=Path(os.environ["LOCALAPPDATA"])/"KrasnodarMigration"/"production-profile-fixtures"
assert d.is_relative_to(allowed.resolve()) and not d.is_symlink()
cfg=json.loads((d/"production-config.json").read_text("utf-8-sig"))
assert re.fullmatch(r"krasnodar-production-test-[a-z0-9-]+",cfg["project"]) and cfg["bind_address"]=="127.0.0.1"
assert cfg["smtp_host"]=="tlsmail" and cfg["smtp_port"]==587 and cfg["smtp_tls_mode"]=="starttls"
origin=cfg["public_origin"];host=urllib.parse.urlsplit(origin).hostname
assert host=="estate-test.invalid"
port=int(cfg["https_port"]);httpport=int(cfg["http_port"]);authority=host+":"+str(port)
assert 18000<=port<=18999 and 18000<=httpport<=18999 and origin=="https://"+authority
cmd=["docker","compose","--env-file",str(d/"runtime.env"),"-f","compose.production.yaml","-f","compose.production-test.yaml"]
preflight=json.loads((d/"preflight-result.json").read_text())
assert preflight["synthetic_fixture"] and preflight["preflight_only"]
expected={k:preflight["local_image_ids"][k] for k in ("web","db","edge","tlsmail")}
assert expected["db"]=="sha256:0dcc9e43c1297c6a47915bf8f02a17485d7bd5915880d806f366f1c46784212e"
assert expected["edge"]=="sha256:5368e8feaed1a8a6fd1f25147c2cad5fa61e6532696463a358bdd49153843810"
assert expected["tlsmail"]=="sha256:f77ac9e44ae96ef2c90b8053ea08c31f8be030f824196b0ae4db6d462c84e51f"

def check(args,code=True):
 p=subprocess.run(args,cwd=ROOT,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,timeout=60)
 if code:assert p.returncode==0,"Local fixture command failed"
 return p
def compose(*args):return check(cmd+list(args)).stdout.decode("utf8").strip()
def db(sql):return compose("exec","-T","db","psql","-XAt","-v","ON_ERROR_STOP=1","-U","postgres","-d","estate","-c",sql)
def runtime():
 result={}
 for svc,want in expected.items():
  cid=compose("ps","-q",svc);assert cid and "\n" not in cid
  obj=json.loads(check(["docker","inspect",cid]).stdout)[0]
  assert obj["Image"]==want and obj["Config"]["Labels"]["com.docker.compose.project"]==cfg["project"]
  net=obj["NetworkSettings"]["Networks"];inner=sum(bool(json.loads(check(["docker","network","inspect",n]).stdout)[0]["Internal"]) for n in net)
  ports=obj["HostConfig"].get("PortBindings") or {}
  if svc in ("web","db","tlsmail"):assert not ports and inner==len(net)
  if svc=="edge":
   assert len(net)==2 and inner==1
   pairs={(p["HostIp"],int(p["HostPort"])) for a in ports.values() for p in a}
   assert pairs=={("127.0.0.1",httpport),("127.0.0.1",port)}
  result[svc]={"image_id":want,"internal_networks":inner,"published_ports":sum(len(x) for x in ports.values())}
 return result
def pulse():
 return json.loads((d/"smtp-test-stats/counts.json").read_text())
ctx=ssl.create_default_context(cafile=str(d/"smtp-test/ca.pem"))
jar={}
session_cookie_flags=[]
def request(path,method="GET",fields=None,headers=None,strict=True):
 assert path.startswith("/") and not path.startswith("//")
 c=http.client.HTTPSConnection(host,port,timeout=10,context=ctx)
 # Explicit loopback transport but canonical SNI/certificate verification. No DNS.
 c._create_connection=lambda address,timeout=None,source_address=None:socket.create_connection(("127.0.0.1",port),timeout,source_address)
 h={"Host":authority,"User-Agent":"Local production fixture acceptance"}
 if jar:h["Cookie"]="; ".join(k+"="+v for k,v in jar.items())
 payload=None
 if fields is not None:
  payload=urllib.parse.urlencode(fields).encode()
  h.update({"Content-Type":"application/x-www-form-urlencoded","Origin":origin,"Referer":origin+"/form/"})
 h.update(headers or {})
 c.request(method,path,body=payload,headers=h);r=c.getresponse();data=r.read();allh=r.getheaders();status=r.status;c.close()
 for k,v in allh:
  if k.lower()=="set-cookie":
   cookie=SimpleCookie();cookie.load(v)
   for n,m in cookie.items():
    jar[n]=m.value
    if n=="JSESSIONID":session_cookie_flags.append(bool(m["secure"] and m["httponly"] and m["samesite"].lower()=="lax"))
 return status,dict((k.lower(),v) for k,v in allh),data
def plain(path,hostval):
 c=http.client.HTTPConnection("127.0.0.1",httpport,timeout=5);c.request("GET",path,headers={"Host":hostval})
 r=c.getresponse();r.read();status=r.status;h=dict((k.lower(),v) for k,v in r.getheaders());c.close();return status,h
rep={"phase":stage,"synthetic_only":True,"project":cfg["project"],"runtime":runtime(),"trusted_tls_ca_verified":True}
assert db("select count(*) from import_batch")=="0" and db("select count(*) from building")=="25"
if stage=="quarantine":
 assert cfg["mail_mode"]=="quarantine" and db("select count(*) from lead")=="0"
 r,h=plain("/form/",host+":"+str(httpport));assert r==308 and h["location"]==origin+"/form/"
 r,_=plain("/", "evil.invalid");assert r==400
 r,_,_=request("/",headers={"Host":"evil.invalid"});assert r==400
 r,h,b=request("/",headers={"Forwarded":"host=evil.invalid;proto=http","X-Forwarded-Proto":"http","X-Forwarded-Host":"evil.invalid","X-Estate-Edge-Token":"untrusted","X-Estate-Client-IP":"203.0.113.99"})
 assert r==200 and "strict-transport-security" in h
 for path in ("/robots.txt","/sitemap.xml"):
  r,_,b=request(path);assert r==200 and origin.encode() in b and b"127.0.0.1:18435" not in b
 r,_,_=request("/actuator/health/readiness");assert r==404
 if cfg["web_image"].endswith("production-profile-media-local"):
  r,mh,mb=request("/media/images/fixture.jfif");assert r==200 and mh.get("content-type","").split(";")[0]=="image/jpeg" and mb[:3]==bytes.fromhex("ffd8ff") and mh.get("x-content-type-options")=="nosniff"
  r,mh,mb=request("/media/images/fixture.png");assert r==200 and mh.get("content-type","").split(";")[0]=="image/png" and mb.startswith(bytes.fromhex("89504e47"))
  r,_,_=request("/media/images/invalid.jfif");assert r==404
  r,_,mb=request("/1/");assert r==200 and b"fixture.jfif" in mb
  rep.update(jfif_jpeg_signature_and_content_type=True,existing_png_unchanged=True,invalid_jfif_refused=True,detail_references_jfif=True)

 # Inspect the backend's redirect from the trusted edge itself, before nginx proxy_redirect.
 # Edge token is read and streamed into curl's config inside the synthetic container, never printed.
 trusted_cmd="token=$(awk '/proxy_set_header X-Estate-Edge-Token/{print $3;exit}' /etc/nginx/nginx.conf | tr -d ';\\r\\n'); [ -n \"$token\" ] && printf 'header = \"X-Estate-Edge-Token: %s\"\\nheader = \"Host: "+authority+"\"\\nheader = \"X-Forwarded-Proto: https\"\\nheader = \"X-Forwarded-Port: "+str(port)+"\"\\n' \"$token\" | curl --config - --silent --show-error --dump-header - --output /dev/null http://web:8080/admin/ | grep -Ei '^(HTTP/|Location:)'"
 upstream=compose("exec","-T","edge","sh","-c",trusted_cmd)
 lines=upstream.splitlines();assert any("302" in line for line in lines if line.startswith("HTTP/"))
 location=next((line.split(":",1)[1].strip() for line in lines if line.lower().startswith("location:")),"")
 assert location==origin+"/login" or location=="/login","Backend emitted an insecure/wrong auth redirect before edge rewrite"

 # Direct web request from a non-edge address, even on an allowed private test network, is rejected.
 code="import urllib.request,urllib.error;req=urllib.request.Request('http://web:8080/',headers={'Host':"+repr(authority)+",'X-Forwarded-Proto':'https','X-Estate-Edge-Token':'forged'});exec('try:\\n r=urllib.request.urlopen(req,timeout=4); print(r.status)\\nexcept urllib.error.HTTPError as e: print(e.code)')"
 direct=compose("exec","-T","tlsmail","python","-c",code);assert direct in ("400","403")
 before=pulse();assert before["connections"]==0 and before["accepted_messages"]==0
 def safe_redirect(loc,path,query=None):
  u=urllib.parse.urlsplit(loc)
  assert u.path==path and not loc.startswith("//") and not u.fragment
  assert (not u.scheme and not u.netloc) or (u.scheme=="https" and u.netloc==authority)
  if query is not None:assert urllib.parse.parse_qs(u.query)==query
  return u.path+("?" + u.query if u.query else "")
 for path,canonical in (("/form?x=one%20two","/form/"),("/1?x=one%20two","/1/")):
  r,h,_=request(path);assert r in (301,308)
  safe_redirect(h.get("location",""),canonical,{"x":["one two"]})
 cookie_checked=False
 for index,path in enumerate(("/form/","/1/"),1):
  r,h,b=request(path);assert r==200
  if not cookie_checked:
   assert session_cookie_flags and all(session_cookie_flags),"Secure/HttpOnly/SameSite=Lax session cookie missing"
   cookie_checked=True
  soup=BeautifulSoup(b,"html.parser");form=soup.select_one("form#forma");assert form
  values={x["name"]:x.get("value","") for x in form.select("input[type=hidden][name]")}
  assert "_csrf" in values and "intent" in values
  values.update({"name":"Синтетика","lastname":"Проверка","middle_name":"Локальная","phone_number":"+79990000001","from_email":"form@example.invalid","time_of_calling":"2027-01-03T14:40","comment_text":"Только синтетическая проверка TLS SMTP "+str(index)+".","consent":"on"})
  r,h,b=request(path,"POST",values);assert r in (302,303),("form response",r)
  dest=safe_redirect(h.get("location",""),path)
  r,_,b=request(dest);assert r==200 and "Форма была отправлена!".encode("utf8") in b
 time.sleep(2)
 assert db("select count(*) from lead")=="2"
 assert db("select count(*) from lead where source='GENERAL' and building_id is null")=="1"
 assert db("select count(*) from lead where source='BUILDING' and building_id=1")=="1"
 row=db("select count(*) from notification_outbox where status='PENDING' and attempts=0");assert row=="2",row
 after=pulse();assert after==before
 # Actual fail-closed startup attempts on this same synthetic network. No ports, no external mail.
 for idx,flag in enumerate(("ESTATE_PRODUCTION_ENABLED=not-approved","ESTATE_MAIL_MODE=deliver","SPRING_MAIL_PROPERTIES_MAIL_SMTP_STARTTLS_REQUIRED=false")):
  name=cfg["project"]+"-negative-"+str(idx)
  try:p=subprocess.run(cmd+["run","--rm","--no-deps","--name",name,"-e",flag,"web"],cwd=ROOT,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=40)
  except subprocess.TimeoutExpired:
   x=check(["docker","inspect",name],False)
   if x.returncode==0:
    info=json.loads(x.stdout)[0];assert info["Config"]["Labels"]["com.docker.compose.project"]==cfg["project"];check(["docker","stop",name],False)
   raise AssertionError("Unsafe alternate production startup did not refuse")
  assert p.returncode!=0,"Unsafe alternate production startup accepted"
 assert pulse()==after and db("select count(*) from notification_outbox where status='PENDING' and attempts=0")=="2"
 rep.update(http_redirect_fixed_origin=True,bad_host_refused=True,spoof_forwarded_headers_ignored=True,backend_trusted_edge_redirect_https_or_relative=True,external_health_hidden=True,direct_untrusted_web_request_refused=True,secure_session_cookie=True,canonical_urls_https=True,both_forms_post_prg_https_or_relative=True,noncanonical_query_retention=True,quarantine_pending_count=2,quarantine_pending_attempts=0,smtp_connections=0,unsafe_startup_refusals=3)
else:
 assert cfg["mail_mode"]=="deliver" and cfg["mail_delivery_approval"]=="explicit-mail-delivery-approved"
 end=time.monotonic()+25
 while time.monotonic()<end:
  row=db("select count(*) from notification_outbox where status='SENT' and attempts=1")
  if row=="2":break
  time.sleep(1)
 else:raise AssertionError("Synthetic delivery did not reach SENT once")
 stats=pulse();assert stats["accepted_messages"]==2 and stats["tls_handshakes"]>=1 and stats["auth_success"]>=1 and stats["rejections"]==0 and stats["body_bytes_discarded"]>0
 assert db("select count(*) from lead")=="2" and db("select count(*) from notification_outbox")=="2"
 rep.update(smtp_starttls_authenticated=True,configured_sender_and_recipient_envelope_verified=True,local_fake_smtp_messages=2,body_discarded=True,duplicate_deliveries=0,each_outbox_sent_once=True,mail_deliver_approval_required=True)
(ROOT/"reports"/("production-"+stage+"-acceptance.json")).write_text(json.dumps(rep,indent=2))
print("PASS synthetic",stage,"acceptance: no external SMTP/DNS/live service.")
