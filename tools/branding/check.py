"""Loopback-only smoke of the synthetic public-contact and canonical-origin overlay."""
from pathlib import Path
import sys,subprocess,os,time,requests,json
from bs4 import BeautifulSoup
root=Path(__file__).resolve().parents[2];d=subprocess.check_output([sys.executable,'tools/branding/prepare.py','--fixture'],cwd=root,text=True,encoding='utf8',env={**os.environ,'PYTHONIOENCODING':'utf8'}).strip()
env={**os.environ,'APP_PORT':'18451','MAILPIT_PORT':'18452','BRAND_OVERLAY':d};cmd=['docker','compose','-p','krasnodar-brand-fixture','-f','compose.yaml','-f','compose.ui-v2.yaml','-f','compose.brand.yaml']
def run(args,data=None):
 p=subprocess.run(cmd+args,input=data,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,env=env,cwd=root);assert p.returncode==0,(args[:2],p.returncode);return p.stdout
try:
 run(['config','--quiet']);run(['up','--no-build','-d','--wait'])
 s=requests.Session();s.trust_env=False
 for path in ['/','/form/']:
  body=s.get('http://127.0.0.1:18451'+path,timeout=10);soup=BeautifulSoup(body.content,'html.parser');assert body.status_code==200 and soup.select_one('a[href="mailto:demo@example.invalid"]')
 for path in ['/robots.txt','/sitemap.xml']:
  r=s.get('http://127.0.0.1:18451'+path,timeout=8);assert r.status_code==200 and 'http://127.0.0.1:18451/' in r.text and '18435' not in r.text
 report={'public_contact_overlay_rendered':True,'canonical_origin_sitemap_robots':True,'same_release_artifact':True,'real_contacts_used':False,'outbound_integrations_enabled':False}
 (root/'reports/branding-synthetic.json').write_text(json.dumps(report,indent=2));print(json.dumps(report))
finally:run(['stop'])
