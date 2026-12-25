"""Read-only local Compose preflight. Does not start any service or contact a remote Docker context."""
from pathlib import Path
import argparse,ipaddress,json,os,re,subprocess
ROOT=Path(__file__).resolve().parents[2]
def req(v,m):
 if not v:raise RuntimeError(m)
def run(*a):return subprocess.check_output(a,cwd=ROOT,stderr=subprocess.DEVNULL,text=True,encoding="utf-8").strip()
def main():
 p=argparse.ArgumentParser();p.add_argument("--deployment-dir",type=Path,required=True);p.add_argument("--expected-web-id",required=True);p.add_argument("--synthetic-test",action="store_true");p.add_argument("--delivery-overlay",action="store_true");a=p.parse_args()
 d=a.deployment_dir.resolve(strict=True);req(d.is_dir() and not d.is_relative_to(ROOT.resolve()) and not a.deployment_dir.is_symlink(),"Private deployment directory required")
 req(re.fullmatch(r"sha256:[0-9a-f]{64}",a.expected_web_id),"Exact local web image digest required")
 ctx=run("docker","context","show");req(run("docker","context","inspect",ctx,"--format","{{.Endpoints.docker.Host}}").startswith(("npipe:","unix:")),"Local Docker context required")
 cfg=json.loads((d/"production-config.json").read_text("utf-8-sig"))
 prepared=json.loads((d/"prepared.json").read_text("utf-8-sig"));req(prepared["prepared_only"] and prepared["fixture"]==a.synthetic_test,"Matching prepared deployment required")
 req(not(a.synthetic_test and a.delivery_overlay),"Fixture must never attach external SMTP egress")
 req((cfg["mail_mode"]=="deliver")== (a.delivery_overlay or a.synthetic_test and cfg["mail_mode"]=="deliver"),"Select delivery overlay only for explicitly approved actual delivery")
 if cfg["mail_mode"]=="deliver":req(cfg.get("mail_delivery_approval")=="explicit-mail-delivery-approved","No approved mail delivery")
 if a.synthetic_test:req(cfg["bind_address"]=="127.0.0.1" and cfg["project"].startswith("krasnodar-production-test-") and cfg["smtp_host"]=="tlsmail","Synthetic local-only target expected")
 files=["-f","compose.production.yaml"]
 if a.synthetic_test:files+=["-f","compose.production-test.yaml"]
 elif a.delivery_overlay:files+=["-f","compose.production-delivery.yaml"]
 cmd=["docker","compose","--env-file",str(d/"runtime.env"),*files]
 data=json.loads(run(*cmd,"config","--format","json"))
 req(data["name"]==cfg["project"],"Compose project altered")
 services=data["services"];nets=data["networks"]
 req(set(services)==({"db","migrate","web","edge","tlsmail"} if a.synthetic_test else {"db","migrate","web","edge"}),"Unexpected production service")
 req(nets["data"]["internal"] and nets["frontend"]["internal"],"Database/frontend network must be internal")
 req(set(services["db"]["networks"])=={"data"} and not services["db"].get("ports"),"Database exposed")
 req(set(services["migrate"]["networks"])=={"data"} and not services["migrate"].get("ports"),"Migration network exposed")
 req(not services["web"].get("ports"),"Direct web port exposed")
 allowed={"data","frontend"}
 if a.synthetic_test:allowed.add("smtp_test");req(nets["smtp_test"]["internal"] and set(services["tlsmail"]["networks"])=={"smtp_test"} and not services["tlsmail"].get("ports"),"Fake SMTP exposed")
 elif a.delivery_overlay:allowed.add("smtp_egress")
 req(set(services["web"]["networks"])==allowed,"Unexpected web network")
 req(set(services["edge"]["networks"])=={"frontend","ingress"},"Unexpected edge network")
 edge_ip=services["edge"]["networks"]["frontend"]["ipv4_address"]
 netdata=nets["frontend"]["ipam"]["config"][0]
 req(ipaddress.ip_address(edge_ip) in ipaddress.ip_network(netdata["subnet"]) and ipaddress.ip_address(edge_ip) not in ipaddress.ip_network(netdata["ip_range"]),"Fixed edge address overlaps dynamic pool")
 env=services["web"]["environment"]
 req(env["SPRING_PROFILES_ACTIVE"]=="production" and env["ESTATE_PRODUCTION_ENABLED"]=="explicit-operator-approved" and env["ESTATE_EDGE_TRUSTED_ADDRESS"]==edge_ip,"Production/edge trust settings altered")
 req(env["ESTATE_PUBLIC_ORIGIN"]==cfg["public_origin"] and env["ESTATE_MAIL_MODE"]==cfg["mail_mode"],"Origin/mail policy altered")
 req(env["ESTATE_MAIL_TLS_MODE"]==cfg["smtp_tls_mode"],"SMTP TLS mode altered")
 req(env["ESTATE_MAIL_STARTTLS_ENABLED"]==str(cfg["smtp_tls_mode"]=="starttls").lower() and env["ESTATE_MAIL_IMPLICIT_ENABLED"]==str(cfg["smtp_tls_mode"]=="implicit").lower(),"SMTP TLS mismatch")
 req(not any("PASSWORD" in k for k in env if not k.endswith("FILE")),"Password environment variable forbidden")
 req(not any(x.get("target")=="bootstrap.password" for x in services["web"]["secrets"]),"Production bootstrap forbidden")
 req(services["web"]["user"]=="10001:10001" and services["web"]["read_only"] and "ALL" in services["web"]["cap_drop"],"Web hardening altered")
 req(services["edge"]["user"]=="101:101" and services["edge"]["read_only"] and "ALL" in services["edge"]["cap_drop"],"Edge hardening altered")
 ports=services["edge"]["ports"];req(len(ports)==2 and {int(x["target"]) for x in ports}=={8080,8443},"Unexpected edge port mapping")
 req(all(x["host_ip"]==cfg["bind_address"] for x in ports),"Unexpected listener binding")
 if a.synthetic_test:req(all(x["host_ip"]=="127.0.0.1" and 18000<=int(x["published"])<=18999 for x in ports),"Fixture listener not loopback high port")
 expected={"db":"sha256:0dcc9e43c1297c6a47915bf8f02a17485d7bd5915880d806f366f1c46784212e","edge":"sha256:5368e8feaed1a8a6fd1f25147c2cad5fa61e6532696463a358bdd49153843810","web":a.expected_web_id,"migrate":a.expected_web_id}
 if a.synthetic_test:expected["tlsmail"]="sha256:f77ac9e44ae96ef2c90b8053ea08c31f8be030f824196b0ae4db6d462c84e51f"
 for name,want in expected.items():req(run("docker","image","inspect",services[name]["image"],"--format","{{.Id}}")==want,"Selected local image digest mismatch: "+name)
 if os.name!="nt" and not a.synthetic_test:
  req(subprocess.run(["sh",str(ROOT/"ops/production/prepare-acls.sh"),"check",str(d)],cwd=ROOT,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL).returncode==0,"Deployment ACL check failed; run exact private ACL utility")
 report={"preflight_only":True,"no_network_or_service_start":True,"synthetic_fixture":a.synthetic_test,"explicit_delivery_overlay":a.delivery_overlay,"local_image_ids":expected,"db_internal_no_ports":True,"web_no_direct_ports":True,"fixed_trusted_edge_address_outside_dynamic_pool":True,"edge_only_explicit_http_https_binding":True,"lab_default_separate":True,"no_auto_bootstrap":True,"smtp_tls_mode":cfg["smtp_tls_mode"],"destination_egress_acl_requires_operator":a.delivery_overlay}
 (d/"preflight-result.json").write_text(json.dumps(report,indent=2))
 print("PASS local Compose preflight: exact image IDs, network and edge/TLS/mail policy; nothing started.")
if __name__=="__main__":
 try:main()
 except RuntimeError as e:print("Preflight refused:",e);raise SystemExit(2)
