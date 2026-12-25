"""Choose two non-overlapping private /28s for an isolated synthetic Docker QA project.
Does not alter host routes or Docker settings. Output consumed by ownercheck only.
"""
import json,subprocess,ipaddress,secrets
def shell(*args):return subprocess.check_output(args,stderr=subprocess.DEVNULL,text=True,encoding='utf8')
used=[]
for line in shell('docker','network','ls','-q').splitlines():
 for n in json.loads(shell('docker','network','inspect',line.strip())):
  for c in n.get('IPAM',{}).get('Config',[]) or []:
   if c.get('Subnet'):
    net=ipaddress.ip_network(c['Subnet'],strict=False)
    if net.version==4:used.append(net)
# Avoid local/downstream route conflicts without printing private network metadata.
routes=json.loads(shell('pwsh','-NoProfile','-Command','[Console]::OutputEncoding=[Text.Encoding]::UTF8; ConvertTo-Json -Compress -InputObject @(Get-NetRoute -AddressFamily IPv4 | Select-Object -ExpandProperty DestinationPrefix)'))
for p in routes:
 if p=='0.0.0.0/0':continue
 try:used.append(ipaddress.ip_network(p,strict=False))
 except ValueError:pass
parents=[ipaddress.ip_network('10.77.0.0/16'),ipaddress.ip_network('10.201.0.0/16'),ipaddress.ip_network('10.253.0.0/16'),ipaddress.ip_network('192.168.252.0/24'),ipaddress.ip_network('198.18.96.0/24')]
candidates=[n for parent in parents for n in parent.subnets(new_prefix=28) if not any(n.overlaps(u) for u in used)]
assert len(candidates)>=2,'No safe explicit local QA subnet found'
chosen=secrets.SystemRandom().sample(candidates,2)
print(json.dumps([str(i) for i in chosen]))
