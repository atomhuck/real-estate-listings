from public_target import HOST,BASE,PROJ,FILE
from pathlib import Path
from urllib.parse import urlsplit,parse_qs
import os,json,re,time,sys,hashlib
from playwright.sync_api import sync_playwright
ROOT=Path(__file__).resolve().parents[2]; dest=ROOT/'reports/ui-review';dest.mkdir(exist_ok=True)
baseline=sys.argv[1]=='before';results=[]
with sync_playwright() as pw:
 for eng in ('chromium','webkit'):
  br=getattr(pw,eng).launch()
  for width in ((360,) if baseline else (360,1440)):
   ctx=br.new_context(viewport={'width':width,'height':860},locale='ru-RU');p=ctx.new_page();p.set_default_timeout(5000);err=[];p.on('pageerror',lambda e:err.append(str(e)))
   p.route('**/*',lambda route:route.continue_() if urlsplit(route.request.url).netloc==HOST else route.abort())
   p.goto(BASE+'/')
   for k in ('price__gt','price__lt'):
    f=p.locator('[name='+k+']');f.fill('');f.press_sequentially('1000000',delay=16);value=f.input_value()
    results.append({'engine':eng,'width':width,'field':k,'value_typed':value,'errors':err.copy()})
    if baseline:continue
    assert value=='1 000 000',(eng,k,value)
    f.press('Home');f.press('ArrowRight');f.press_sequentially('2');assert f.input_value()=='12 000 000' and f.evaluate('e=>e.selectionStart')==2
    f.press('Backspace');assert f.input_value()=='1 000 000' and f.evaluate('e=>e.selectionStart')==1
    # Delete across the thousands separator without becoming stuck at the same space.
    f.press('ArrowRight');f.press('Backspace');assert re.sub(r'\D','',f.input_value())=='000000'
    f.fill('');assert f.input_value()==''
    # Browser insertText sends actual input replacement, including separators and currency from a pasted string.
    f.focus();p.keyboard.insert_text('2\u202f345\u00a0678 ₽');assert f.input_value()=='2 345 678'
    f.press('ControlOrMeta+a');f.press('Backspace');assert f.input_value()==''
   if not baseline:
    p.locator('[name=price__gt]').press_sequentially('1000000');p.locator('[name=price__lt]').press_sequentially('6000000');p.get_by_role('button',name='Показать',exact=True).click();p.wait_for_url('**/*price__gt=1000000*');q=parse_qs(urlsplit(p.url).query);assert q['price__gt']==['1000000'] and q['price__lt']==['6000000'],q
    assert p.locator('.property-card a').evaluate_all('(xs)=>xs.map(x=>x.getAttribute("href"))')==['/1001/','/1002/']
    p.reload();assert p.locator('[name=price__gt]').input_value()=='1 000 000';assert p.locator('[name=price__lt]').input_value()=='6 000 000'
    # Equal-to boundaries exclude the rich item.
    p.locator('[name=price__lt]').fill('5400000');p.get_by_role('button',name='Показать',exact=True).click();p.wait_for_url('**/*price__lt=5400000*');assert p.locator('.property-card').count()==0
   p.screenshot(path=str(dest/('price-'+sys.argv[1]+'-'+eng+'-'+str(width)+'.png')));ctx.close()
  br.close()
(dest/('price-'+sys.argv[1]+'.json')).write_text(json.dumps(results,ensure_ascii=False,indent=2),'utf8');print(json.dumps(results,ensure_ascii=False))
