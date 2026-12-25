"""Make a private, local template overlay from the verified JAR, never from production settings.
Only public contact details are accepted; analytics, SMTP and map credentials are intentionally unsupported here."""
from pathlib import Path
import os,json,argparse,zipfile,html,re,urllib.parse,secrets
root=Path(__file__).resolve().parents[2];home=Path(os.environ['LOCALAPPDATA'])/'KrasnodarMigration'/'branding'
def safe_label(x):
 assert isinstance(x,str) and 0<len(x)<=90 and re.fullmatch(r'[\w\s.,:+()—-]+',x) and '\n' not in x
 return html.escape(x,quote=True)
def prepare(config):
 allowed={'canonical_origin','contact_label','public_phone','public_email','public_whatsapp','map_mode','map_browser_keyfile'}
 assert set(config)<=allowed and 'contact_label' in config
 label=safe_label(config['contact_label']); links=[]
 tel=config.get('public_phone')
 if tel:
  assert re.fullmatch(r'\+[1-9][0-9]{6,14}',tel);links.append('<li><a href="tel:'+tel+'">'+html.escape(tel)+'</a></li>')
 mail=config.get('public_email')
 if mail:
  assert isinstance(mail,str) and len(mail)<=200 and re.fullmatch(r'[A-Za-z0-9._+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,24}',mail)
  links.append('<li><a href="mailto:'+html.escape(mail,quote=True)+'">'+html.escape(mail)+'</a></li>')
 wa=config.get('public_whatsapp')
 if wa:
  assert isinstance(wa,str) and re.fullmatch(r'[1-9][0-9]{6,14}',wa);links.append('<li><a href="https://wa.me/'+wa+'" rel="noopener noreferrer">WhatsApp</a></li>')
 assert links
 origin=config['canonical_origin'];u=urllib.parse.urlsplit(origin)
 assert not u.username and not u.password and not u.query and not u.fragment and u.path in ('','/') and u.hostname
 if u.hostname in ('localhost','127.0.0.1'):assert u.scheme=='http' and u.port in (18435,18449,18451,18625,18627)
 else:assert u.scheme=='https' and u.port in (None,443) and re.fullmatch(r'[a-z0-9.-]+\.[a-z]{2,63}',u.hostname)
 origin=origin.rstrip('/');d=home/('overlay-'+secrets.token_hex(4));d.mkdir(parents=True,exist_ok=False)
 jar=root/'backend/target/krasnodar-1.0.0-local.jar'; assert jar.is_file(), 'Build backend first'
 with zipfile.ZipFile(jar) as z:
  for n in z.namelist():
   if n.startswith('BOOT-INF/classes/templates/') and n.endswith('.html'):
    rel=n.removeprefix('BOOT-INF/classes/templates/');assert not Path(rel).is_absolute() and '..' not in Path(rel).parts
    target=d/'templates'/rel;target.parent.mkdir(parents=True,exist_ok=True);s=z.read(n).decode()
    if rel in ('catalog.html','detail.html','form.html'):
     block='<nav class="site-public-contact" aria-label="'+label+'"><strong>'+label+'</strong><ul>'+''.join(links)+'</ul></nav>'
     assert '</header>' in s;s=s.replace('</header>',block+'</header>',1)
    target.write_text(s,'utf8')
 nginx=(root/'ops/edge/nginx.conf').read_text('utf8')
 # Fixed input only; Host never controls canonical URLs.
 nginx=nginx.replace('location / { set $web_upstream',"""location / { sub_filter_types text/plain application/xml; sub_filter_once off; proxy_set_header Accept-Encoding ""; sub_filter 'http://127.0.0.1:18435' '"""+origin+"""'; set $web_upstream""")
 assert 'sub_filter_types' in nginx
 (d/'proxy.conf').write_text(nginx,'utf8');from map_overlay import attach;attach(d,config.get('map_mode','disabled'),origin,config.get('map_browser_keyfile'));return d
if __name__=='__main__':
 p=argparse.ArgumentParser();g=p.add_mutually_exclusive_group(required=True);g.add_argument('--fixture',action='store_true');g.add_argument('--owner-file',type=Path);a=p.parse_args()
 if a.fixture:c={'canonical_origin':'http://127.0.0.1:18451','map_mode':'mock','contact_label':'Тестовый контакт','public_email':'demo@example.invalid'}
 else:
  assert a.owner_file.resolve().is_relative_to(home.resolve()) and not a.owner_file.is_symlink() and a.owner_file.stat().st_size<=4096
  c=json.loads(a.owner_file.read_text('utf-8-sig'))
 d=prepare(c);print(d) # Filesystem location only; never prints configuration values.
