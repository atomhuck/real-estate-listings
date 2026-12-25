from pathlib import Path
from urllib.parse import urlsplit,parse_qs,quote
import json,re,hashlib,time,statistics
from bs4 import BeautifulSoup
from PIL import Image,ImageChops,ImageStat
from playwright.sync_api import sync_playwright
from lab import root,session
import subprocess
assert subprocess.check_output(['docker','inspect','--format','{{.Image}}','krasnodar-migration-20261225-web-1'],cwd=root,text=True).strip()==json.loads((root/'dist/fidelity-rc-manifest.json').read_text('utf8'))['image_id']
old='http://127.0.0.1:18441';new='http://127.0.0.1:18625'
s=session(); cases=[]
queries=['','?page=2','?page=bad','?page=0','?page=-10','?page=2&page=3','?price__gt=1+000&price__lt=3000','?price__gt=1%2B000&price__lt=3000','?price=2000','?name_text='+quote('тестовый жк 1'),'?name_text=%25','?name_text=_','?name_text='+quote('ё'),'?price__gt='+('9'*42)]
queries.extend(['?price=-1000','?price=1000.5','?price=abc','?price=1,000','?price=1e3','?price=%2B1000'])
for query in queries:
 sides={}
 for who,base in [('Django',old),('Spring',new)]:
  r=s.get(base+'/'+query,timeout=10);b=BeautifulSoup(r.content,'html.parser')
  ids=[int(re.search(r'/(\d+)/',t['href'])[1]) for t in b.select('.property-card a[href]') if re.search(r'/(\d+)/',t['href'])]
  sides[who]={'status':r.status_code,'ids':ids}
 cases.append({'query':query,'equal':sides['Django']==sides['Spring'],'sides':sides})
dom={}
for path in ['/','/1/','/form/','/robots.txt','/sitemap.xml','/api-auth/login/','/admin/','/form','/1','/999999/']:
 sides={}
 for who,base in [('Django',old),('Spring',new)]:
  r=s.get(base+path,timeout=10,allow_redirects=False);b=BeautifulSoup(r.content,'html.parser')
  sides[who]={'status':r.status_code,'type':r.headers.get('Content-Type','').split(';')[0],'title':b.title.get_text(strip=True) if b.title else '', 'fields':sorted({x.get('name') for x in b.select('form [name]') if x.get('name')})}
 dom[path]=sides
dest=root/'reports'/'fidelity-synthetic-parity';dest.mkdir(exist_ok=True)
vendor=root/'backend/src/main/resources/static/vendor'
def external(route):
 u=route.request.url;name=hashlib.sha256(u.encode()).hexdigest()[:10]+'-'+urlsplit(u).path.rsplit('/',1)[-1];p=vendor/name
 if urlsplit(u).netloc in ['127.0.0.1:18441','127.0.0.1:18625']:route.continue_()
 elif p.is_file():route.fulfill(body=p.read_bytes(),content_type='text/css' if name.endswith('.css') else 'application/javascript')
 else:route.abort()
visual=[]
with sync_playwright() as pw:
 for engine in ['chromium','webkit']:
  br=getattr(pw,engine).launch()
  for width in [360,768,1440]:
   ctx=br.new_context(viewport={'width':width,'height':900});ctx.route('**/*',external)
   for path,key in [('/','catalog'),('/1/','detail'),('/form/','form')]:
    ims=[]
    for base,suf in [(old,'django'),(new,'spring')]:
     p=ctx.new_page();resp=p.goto(base+path);assert resp and resp.status==200;p.wait_for_load_state('networkidle');name=dest/f'{engine}-{width}-{key}-{suf}.png';p.screenshot(path=str(name));ims.append(Image.open(name).convert('RGB'));p.close()
    stat=ImageStat.Stat(ImageChops.difference(*ims));diff=round(sum(stat.mean)/(3*255)*100,2)
    visual.append({'engine':engine,'width':width,'page':key,'mean_pixel_distance_pct':diff})
   ctx.close()
  br.close()
rep={'ordered_catalog_cases':cases,'equal_queries':sum(c['equal'] for c in cases),'total_queries':len(cases),'routes':dom,'screenshot_pairs':visual,'note':'Pixel distance is diagnostic only. Both browsers block external requests; original SRI dependencies served from local verified copies. Deliberate form, gallery, consent, map and pagination changes require review.'}
(root/'reports/fidelity-parity.json').write_text(json.dumps(rep,ensure_ascii=False,indent=2),'utf8');print('Query agreement:',rep['equal_queries'],'/',len(cases),'screenshot pairs:',len(visual))

assert rep['equal_queries']==rep['total_queries'] and len(visual)==18
