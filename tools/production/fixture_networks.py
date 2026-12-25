"""Choose non-overlapping local private QA /28 networks; no route/config changes."""
import ipaddress,json,secrets,subprocess
def run(*a):return subprocess.check_output(a,text=True,encoding="utf-8",stderr=subprocess.DEVNULL).strip()
used=[]
for line in run("docker","network","ls","-q").splitlines():
 for obj in json.loads(run("docker","network","inspect",line)):
  for c in obj.get("IPAM",{}).get("Config",[]) or []:
   if c.get("Subnet"):
    n=ipaddress.ip_network(c["Subnet"],strict=False)
    if n.version==4:used.append(n)
routes=json.loads(run("pwsh","-NoProfile","-Command","[Console]::OutputEncoding=[Text.Encoding]::UTF8; ConvertTo-Json -Compress -InputObject @(Get-NetRoute -AddressFamily IPv4 | Select-Object -ExpandProperty DestinationPrefix)"))
for p in routes:
 if p=="0.0.0.0/0":continue
 try:used.append(ipaddress.ip_network(p,strict=False))
 except ValueError:pass
pools=[ipaddress.ip_network(n) for n in ("10.77.0.0/16","10.201.0.0/16","10.253.0.0/16","192.168.252.0/24")]
candidates=[n for p in pools for n in p.subnets(new_prefix=28) if not any(n.overlaps(u) for u in used)]
assert len(candidates)>=4,"No nonoverlapping local fixture subnets available"
print(json.dumps([str(n) for n in secrets.SystemRandom().sample(candidates,4)]))
