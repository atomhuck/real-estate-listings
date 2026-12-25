from public_target import HOST,BASE,PROJ,FILE
from pathlib import Path
import time,os,json,re,hashlib,subprocess,uuid
from urllib.parse import urlsplit,parse_qs,urljoin
from playwright.sync_api import sync_playwright
from bs4 import BeautifulSoup
import requests
root=Path(__file__).resolve().parents[2];before='http://127.0.0.1:18453';after=BASE;dest=root/'reports/integrated-ui-review';dest.mkdir(exist_ok=True);vendor=root/'backend/src/main/resources/static/vendor'
def poll(fn,sec=5):
 end=time.monotonic()+sec
 while time.monotonic()<end:
  try:
   if fn():return True
  except Exception:pass
  time.sleep(.07)
 return False
def sql(query):
 assert query.lower().startswith('select')
 return subprocess.check_output(['docker','compose','-p',PROJ,'exec','-T','db','psql','-U','postgres','-d','estate','-XAtq','-c',query],text=True,encoding='utf8',cwd=root).strip()
assert sql("select count(*) from import_batch")=='0'
def routes(tab,base,external,failed):
 def handle(route):
  u=route.request.url;own=urlsplit(u).netloc==urlsplit(base).netloc
  if own:
   if base==before and '/__testfonts/' in urlsplit(u).path:
    font=root/'backend/src/main/resources/static/fonts'/Path(urlsplit(u).path).name
    if font.is_file():route.fulfill(body=font.read_bytes(),content_type='font/ttf');return
   route.continue_();return
  external.add(urlsplit(u).hostname)
  if base==before:
   if urlsplit(u).hostname=='fonts.googleapis.com':
    css=(root/'backend/src/main/resources/static/fonts/site-fonts.css').read_text('utf8').replace('/static/fonts/',base+'/__testfonts/')
    route.fulfill(body=css,content_type='text/css');return
   font=root/'backend/src/main/resources/static/fonts'/Path(urlsplit(u).path).name
   if '/fonts/' in urlsplit(u).path and font.is_file():route.fulfill(body=font.read_bytes(),content_type='font/woff2' if u.split('?')[0].endswith('woff2') else 'application/octet-stream');return
   name=hashlib.sha256(u.encode()).hexdigest()[:10]+'-'+urlsplit(u).path.rsplit('/',1)[-1];path=vendor/name
   if path.is_file():route.fulfill(body=path.read_bytes(),content_type='text/css' if name.endswith('.css') else 'application/javascript');return
  route.abort()
 tab.route('**/*',handle)
 tab.on('response',lambda r:failed.add((r.status,urlsplit(r.url).path)) if r.status>=400 and urlsplit(r.url).netloc==urlsplit(base).netloc else None)
res=[];errors=[];outside=set();broken=set();old_out=set();old_broken=set();pages=['/','/1001/','/form/']
def snap(p,name):p.screenshot(path=str(dest/(name+'.png')))
def check(yes,name):
 if not yes:raise AssertionError(name)
with sync_playwright() as pw:
 for eng in ('chromium','webkit'):
  br=getattr(pw,eng).launch()
  for width in (360,768,1440):
   rec={'engine':eng,'width':width,'checks':[],'failures':[]};res.append(rec)
   for base,side in [(before,'django'),(after,'spring')]:
    ctx=br.new_context(viewport={'width':width,'height':860},locale='ru-RU');p=ctx.new_page();p.set_default_timeout(5000);routes(p,base,old_out if side=='django' else outside,old_broken if side=='django' else broken)
    js_errors=[];p.on('pageerror',lambda e:js_errors.append(str(e)[:140]))
    for path in pages:
     try:
      r=p.goto(base+path);check(r.status==200,side+' route '+path);p.wait_for_load_state('networkidle');key={'/':'catalog','/1001/':'detail','/form/':'form'}[path];snap(p,f'{eng}-{width}-{key}-{side}');overflow=p.evaluate('document.documentElement.scrollWidth-document.documentElement.clientWidth')
      rec[side+'_'+key+'_overflow_px']=overflow
      if side=='spring':check(overflow<=2,key+' page is wider than viewport by '+str(overflow))
      if path=='/1001/':check('Демо-квартал' in p.locator('body').inner_text(),side+' rich fixture');check(p.locator('img').count()>=3,side+' missing gallery')
     except Exception as e:rec['failures'].append(side+' '+path+' '+str(e)[:190])
    if side=='django':
     try:
      p.goto(base+'/');rec['original_no_user_sort_control']=p.locator('[name*=sort]').count()==0
      lo=p.locator('[name=price__gt]');hi=p.locator('[name=price__lt]')
      for f in (lo,hi):f.fill('');f.press_sequentially('1000000');check(f.input_value()=='1 000 000','Django live format')
      p.goto(base+'/');p.get_by_placeholder('Название ЖК').fill('Демо-кв');p.get_by_role('button',name='Демо-квартал «Южный сад»').click();p.wait_for_load_state('networkidle');check(p.locator('.property-card').count()==1,'Django suggestion');p.locator('.property-card a').first.click();p.wait_for_url('**/1001/')
      car=p.locator('#carouselExampleIndicators');first=car.locator('.carousel-item.active img').get_attribute('src');car.locator('.carousel-control-next').click();check(poll(lambda:car.locator('.carousel-item.active img').get_attribute('src')!=first),'Django next');car.locator('.carousel-control-prev').click();check(poll(lambda:car.locator('.carousel-item.active img').get_attribute('src')==first),'Django previous')
      c=p.get_by_role('button',name=re.compile('Описание'));c.click();check(poll(lambda:p.get_by_text('Синтетическое описание квартала для проверки интерфейса.',exact=True).is_visible()),'Django description');p.get_by_role('button',name='Студия',exact=True).click();check(poll(lambda:p.locator('#collapseExample1').is_visible()),'Django studio');p.get_by_role('button',name=re.compile('Оставить заявку')).click();p.wait_for_url('**/#forma');check(poll(lambda:p.locator('#forma').bounding_box()['y']<820),'Django anchor')
      rec['legacy_interactive_baseline']='verified'
     except Exception as e:rec['legacy_interactive_baseline']='not confirmed: '+str(e)[:180]
     ctx.close();continue
    def step(name,f):
     try:f();rec['checks'].append(name)
     except Exception as e:rec['failures'].append(name+' '+str(e)[:240])
    def search():
     p.goto(base+'/');q=p.get_by_placeholder('Название ЖК');q.fill('Демо-кв');btn=p.get_by_role('button',name='Демо-квартал «Южный сад»');btn.wait_for();snap(p,f'{eng}-{width}-suggestions');btn.click();check(poll(lambda:p.locator('.property-card').count()==1),'one filtered card');check('name_text=' in p.url,'filter URL');check(p.locator('.property-card a').first.get_attribute('href')=='/1001/','right fixture');p.goto(base+'/');q.fill('Демо-кв');q.press('ArrowDown');q.press('Enter');check(poll(lambda:'/1001/'==p.locator('.property-card a').first.get_attribute('href') and p.locator('.property-card').count()==1),'keyboard selection');q.fill('abc');p.locator('.search-clear').click();check(q.input_value()=='','clear search input')
    step('suggestion click, keyboard and clear',search)
    def sliders():
     p.goto(base+'/');lo=p.locator('#price-range-min');hi=p.locator('#price-range-max');lo.focus();lo.press('ArrowRight');check(int(re.sub(r'\D','',p.locator('[name=price__gt]').input_value()) or 0)>0,'minimum slider not synced');hi.focus();hi.press('ArrowLeft');check(0<int(re.sub(r'\D','',p.locator('[name=price__lt]').input_value()) or 0)<5400000,'maximum slider not synced');p.get_by_role('button',name='Показать',exact=True).click();p.wait_for_url('**/*price__gt=*');check('price__gt' in p.url,'submit filter');p.get_by_role('link',name='Сбросить фильтры').click();check(p.locator('.property-card').count()==12 and not urlsplit(p.url).query,'reset filters')
    step('both sliders, submit and reset',sliders)
    def pager():
     p.goto(base+'/?name_text=Тестовый+ЖК');p.locator('.pagination').get_by_role('link',name='2',exact=True).click();p.wait_for_url('**/*page=2*');q=parse_qs(urlsplit(p.url).query);check(q.get('page')==['2'] and 'name_text' in q,'single page and filter');ids=p.locator('.property-card a').evaluate_all('(xs)=>xs.map(x=>x.getAttribute("href"))');check(ids[0]=='/13/' and ids[-1]=='/24/','stable order');p.reload();check(p.locator('.property-card a').first.get_attribute('href')=='/13/','refresh lost filter');p.locator('.property-card a').first.click();p.wait_for_url('**/13/');p.go_back();check(poll(lambda:p.locator('.property-card a').first.get_attribute('href')=='/13/'),'Back lost results')
    step('pagination, stable order, reload and Back',pager)
    def detail():
     p.goto(base+'/1001/');gal=p.locator('#carouselExampleIndicators');photos=gal.locator('.carousel-item img');check(photos.count()==3,'three carousel photos');check(gal.locator('.carousel-item.active img').evaluate('e=>e.complete&&e.naturalWidth>0'),'first photo loaded');gal.focus()
     active=lambda:gal.locator('.carousel-item.active img').get_attribute('src')
     first=active();p.locator('#photo-next').click();check(poll(lambda:active()!=first),'next photo did not change');p.locator('#photo-prev').click();check(poll(lambda:active()==first),'prev did not restore first photo')
     gal.get_by_role('button',name='Фото 3',exact=True).click();check(poll(lambda:active().endswith('demo-evening.png')),'third dot not selected');gal.press('ArrowRight');check(poll(lambda:active()==first),'keyboard wrap failed');snap(p,f'{eng}-{width}-gallery-checked')

     b=p.get_by_role('button',name=re.compile('Описание'));b.click();check(p.get_by_text('Синтетическое описание квартала для проверки интерфейса.',exact=True).is_visible(),'description closed');b.click();check(not p.get_by_text('Синтетическое описание квартала для проверки интерфейса.',exact=True).is_visible(),'description did not collapse')
     for name in ['Студия','1-комнатная квартира','2-х комнатная квартира']:
      b=p.get_by_role('button',name=name,exact=True);panel=p.locator(b.get_attribute('data-target'));b.click();check(panel.is_visible() and len(panel.inner_text().strip())>0,'layout collapsed '+name);b.click();check(not panel.is_visible(),'layout did not close')
     a=p.locator('a[href="#forma"]');a.focus();a.press('Enter');check(poll(lambda:p.url.endswith('#forma') and 0<=p.locator('#forma').bounding_box()['y']<820),'keyboard anchor');snap(p,f'{eng}-{width}-anchor')
    step('gallery next/back, description, 3 layouts and keyboard anchor',detail)
    def forms():
     for path in ('/form/','/1001/'):
      p.goto(base+path);f=p.locator('form#forma');f.get_by_role('button',name='Отправить').click();check(f.locator(':invalid').count()>0,'empty form accepted')
      for k,v in {'name':'Синтетика','lastname':'Пример','middle_name':'Иванович','phone_number':'12345','from_email':'test@example.invalid'}.items():f.locator('[name='+k+']').fill(v)
      f.locator('[name=time_of_calling]').fill('03/01/2027 14:40');f.locator('label[for=customControlValidation1]').click();f.get_by_role('button',name='Отправить').click();p.get_by_text('Введите российский номер',exact=True).wait_for(timeout=5000)
      f.locator('[name=time_of_calling][data-enhanced="1"]').wait_for(state='visible',timeout=6000)
      check(f.locator('[name=name]').input_value()=='Синтетика' and f.locator('[name=time_of_calling]').input_value()=='03/01/2027 14:40','valid values lost');snap(p,f'{eng}-{width}-server-error-'+('detail' if path=='/1001/' else 'form'))
      key=str(uuid.UUID(f.locator('[name=intent]').input_value()));f.locator('[name=phone_number]').fill('+79990000001');f.get_by_role('button',name='Отправить').click();p.get_by_text('Форма была отправлена!',exact=True).wait_for(timeout=5000);p.reload();check(sql("select count(*) from lead where intent='"+key+"'")=='1','refresh duplicate')
    step('native validation, server errors, retained fields, consent and PRG on both forms',forms)
    rec['js_errors']=js_errors;ctx.close()
  br.close()
# Public anchors/assets only. Never follow outgoing links.
client=requests.Session();client.trust_env=False;links=set()
for path in pages:
 soup=BeautifulSoup(client.get(after+path,timeout=4).content,'html.parser')
 for tag in soup.select('a[href],link[href],img[src],script[src]'):
  u=urlsplit(urljoin(after+path,tag.get('href') or tag.get('src') or ''))
  if u.netloc==HOST:links.add(u.path+('?' +u.query if u.query else ''))
link_errors={u:client.get(after+u,allow_redirects=False,timeout=4).status_code for u in links};link_errors={u:t for u,t in link_errors.items() if not (200<=t<400)}
report={'runs':res,'new_external_attempts':sorted(outside),'new_bad_assets':sorted(broken),'old_external_attempts_blocked':sorted(old_out),'old_unresolved_resources':sorted(old_broken),'local_links_checked':len(links),'broken_local_links':link_errors}
(dest/'deep-public.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),'utf8')
print(json.dumps({'combinations':len(res),'checks':sum(len(x['checks']) for x in res),'failures':[(x['engine'],x['width'],x['failures']) for x in res if x['failures']],'new_errors':[x['js_errors'] for x in res if x['js_errors']],'external':sorted(outside),'bad_assets':sorted(broken),'broken':link_errors},ensure_ascii=False))
