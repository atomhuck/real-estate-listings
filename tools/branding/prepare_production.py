"""Prepare explicit public branding + isolated map viewer outside the source checkout.

Usage: python tools/branding/prepare_production.py --deployment-dir <existing-private-dir>
Reads only <dir>/owner-branding.json and, for yandex mode, <dir>/map-browser-key.
Writes new <dir>/branding atomically; refuses overwrite/links. No network calls.
The Yandex browser key is deliberately public in the viewer, not a server credential.
"""
from pathlib import Path
import argparse,hashlib,json,os,re,shutil,tempfile,urllib.parse
SRC=Path(__file__).resolve().parents[2]
ASSETS=Path(__file__).resolve().parent/'assets'
class BrandingError(ValueError):pass
def require(ok,msg):
 if not ok:raise BrandingError(msg)
def origin_value(v,test=False):
 require(isinstance(v,str) and len(v)<=260,'Invalid canonical origin')
 u=urllib.parse.urlsplit(v)
 require(u.scheme=='https' and u.hostname and not u.username and not u.password and not u.query and not u.fragment and u.path in ('','/') ,'Canonical origin must be HTTPS hostname only')
 h=u.hostname
 require(re.fullmatch(r'(?=.{1,253}$)(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?',h) is not None and not h.replace('.','').isdigit(),'Canonical hostname invalid')
 if test:
  require(h.endswith('.invalid') and u.port is not None and 1024<=u.port<=65535,'Synthetic origin requires .invalid hostname and high port')
  expected='https://'+h+':'+str(u.port)
 else:
  require(u.port is None and not h.endswith(('.invalid','.test','.localhost','.example','.local')),'Production host must be non-reserved without a port')
  expected='https://'+h
 require(v==expected,'Canonical origin must use exact lower-case host without path or default port')
 return expected
def propescape(x):
 out=[]
 for c in x:
  n=ord(c)
  if c=='\\':out.append('\\\\')
  elif 32<=n<127:out.append(c)
  else:
   if n<=0xffff:out.append('\\u%04x'%n)
   else:
    n-=0x10000;out.append('\\u%04x\\u%04x'%(0xd800+(n>>10),0xdc00+(n&1023)))
 return ''.join(out)
def safe_file(root,name,limit):
 p=root/name
 require(p.is_file() and not p.is_symlink() and p.resolve().parent==root and p.stat().st_size<=limit,'Invalid deployment file: '+name)
 return p
def validate(root,config,test=False):
 keys={'canonical_origin','contact_label','public_phone','public_email','public_whatsapp','map_mode'}
 require(isinstance(config,dict) and set(config)<=keys and {'canonical_origin','contact_label','map_mode'}<=set(config),'Unknown/missing branding keys')
 origin=origin_value(config['canonical_origin'],test)
 label=config['contact_label'];require(isinstance(label,str) and 1<=len(label)<=90 and re.fullmatch(r'[\w .,:+()—-]+',label) is not None and label.strip()==label,'Invalid contact label')
 phone=config.get('public_phone','');mail=config.get('public_email','');wa=config.get('public_whatsapp','')
 require(isinstance(phone,str) and (not phone or re.fullmatch(r'\+[1-9][0-9]{6,14}',phone)),'Invalid public telephone')
 require(isinstance(mail,str) and (not mail or len(mail)<=200 and re.fullmatch(r'[A-Za-z0-9._+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,63}',mail)),'Invalid public email')
 require(isinstance(wa,str) and (not wa or re.fullmatch(r'[1-9][0-9]{6,14}',wa)),'Invalid public WhatsApp')
 require(bool(phone or mail or wa),'At least one explicit public contact required')
 mode=config['map_mode'];require(mode in ('disabled','mock','yandex'),'Invalid map mode')
 require(mode!='mock' or test,'Mock map is synthetic-test only; explicitly use --synthetic-test')
 browser_key=None
 if mode=='yandex':
  browser_key=safe_file(root,'map-browser-key',512).read_text('utf-8-sig').strip()
  require(re.fullmatch(r'[A-Za-z0-9._-]{8,128}',browser_key) is not None,'Invalid Yandex browser key format')
  require(not test,'Synthetic-test must not prepare live SDK mode')
 else:
  require(not (root/'map-browser-key').exists(),'Unexpected browser key for disabled/mock mode')
 return origin,label,phone,mail,wa,mode,browser_key
def edge_snippet(mode):
 deny='location ^~ /integrations/ { return 404; }\n'
 if mode=='disabled':return deny
 providers=' https://api-maps.yandex.ru https://geocode-maps.yandex.ru https://yastatic.net https://*.maps.yandex.net https://*.maps.yandex.ru' if mode=='yandex' else ''
 fonts=' https://yastatic.net' if mode=='yandex' else ''
 csp=("default-src 'none'; script-src 'self'"+providers+"; style-src 'self' 'unsafe-inline'"+fonts+
      "; img-src 'self' data:" + providers + "; connect-src "+(providers.strip() if providers else "'none'")+
      "; font-src 'self' data:" + fonts + "; object-src 'none'; base-uri 'none'; form-action 'none'; frame-src 'none'; frame-ancestors 'self'; sandbox allow-scripts")
 common='''    add_header X-Content-Type-Options nosniff always;
    add_header Cache-Control "no-store" always;
    add_header Referrer-Policy strict-origin-when-cross-origin always;
'''
 loc='''location = /integrations/map-frame.html {
    alias /brand-public/map-frame.html;
    default_type text/html;
    types { text/html html; }
'''+common+'''    add_header X-Frame-Options SAMEORIGIN always;
    add_header Content-Security-Policy "'''+csp+'''" always;
}
'''
 for name in ['map-main.js','map-frame.js']+(['ymaps-mock.js'] if mode=='mock' else []):
  loc+='location = /integrations/'+name+' {\n    alias /brand-public/'+name+';\n    default_type application/javascript;\n    types { application/javascript js; }\n'+common+'}\n'
 return loc+deny
def prepare(root,test=False):
 require(root.is_absolute() and root.is_dir() and not root.is_symlink(),'Existing absolute deployment directory required')
 root=root.resolve(strict=True)
 require(not root.is_relative_to(SRC.resolve()) and not SRC.resolve().is_relative_to(root),'Deployment directory must be outside source checkout')
 require(not any(p.lower() in ('onedrive','.git') for p in root.parts),'Deployment directory cannot be in Git/OneDrive')
 require(not any((p/'.git').exists() for p in (root,*root.parents)),'Deployment directory cannot be inside Git')
 final=root/'branding';require(not final.exists() and not final.is_symlink(),'Branding output exists; use a new deployment directory')
 config=json.loads(safe_file(root,'owner-branding.json',4096).read_text('utf-8-sig'))
 origin,label,phone,mail,wa,mode,key=validate(root,config,test)
 with tempfile.TemporaryDirectory(prefix='.brand-stage-',dir=root) as tmp:
  stage=Path(tmp)/'branding';stage.mkdir(mode=0o700)
  pub=stage/'public';pub.mkdir(mode=0o700)
  props={'estate.branding.origin':origin,'estate.branding.contact-label':label,'estate.branding.public-phone':phone,'estate.branding.public-email':mail,'estate.branding.public-whatsapp':wa,'estate.branding.map-mode':mode}
  prop=stage/'branding.properties';prop.write_text(''.join(f'{k}={propescape(v)}\n' for k,v in props.items()),encoding='ascii')
  if mode!='disabled':
   names=['map-main.js','map-frame.js']+(['ymaps-mock.js'] if mode=='mock' else [])
   for name in names:shutil.copyfile(ASSETS/name,pub/name)
   cfg={'mode':mode}
   if key is not None:cfg['browserKey']=key
   viewer='''<!doctype html><html lang="ru"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>Карта ЖК</title><style>html,body{margin:0;font:14px system-ui}#canvas{height:275px;background:#ece9e1}#state{padding:.5em}</style></head><body data-state="idle"><p id="state" role="status"></p><div id="canvas" hidden></div><script type="application/json" id="map-config">'''+json.dumps(cfg,ensure_ascii=True,separators=(',',':'))+'''</script><script defer src="/integrations/map-frame.js"></script></body></html>'''
   (pub/'map-frame.html').write_text(viewer,'utf8')
  (stage/'map-edge.conf').write_text(edge_snippet(mode),'utf8')
  files={str(f.relative_to(stage).as_posix()):hashlib.sha256(f.read_bytes()).hexdigest() for f in sorted(stage.rglob('*')) if f.is_file()}
  (stage/'branding-manifest.json').write_text(json.dumps({'schema':1,'map_mode':mode,'file_sha256':files},indent=2),'utf8')
  # If another process races us, don't overwrite an existing deployment.
  require(not final.exists(),'Branding target appeared during preparation')
  stage.rename(final)
 return final
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--deployment-dir',type=Path,required=True);p.add_argument('--synthetic-test',action='store_true');args=p.parse_args()
 try:prepare(args.deployment_dir,args.synthetic_test);print('Branding overlay prepared; no network request or credentials printed.')
 except (ValueError,OSError,json.JSONDecodeError) as e:
  print('Branding preparation rejected:',str(e) if isinstance(e,BrandingError) else type(e).__name__);raise SystemExit(2)
