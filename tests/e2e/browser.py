from pathlib import Path
import json
from urllib.parse import urlsplit
from playwright.sync_api import sync_playwright
from lab import BASE,PROFILE,REPORT_DIR
root=Path(__file__).resolve().parents[2]; dest=REPORT_DIR/'synthetic-ui';dest.mkdir(exist_ok=True)
b=BASE;results=[]
with sync_playwright() as pw:
 for engine in ['chromium','webkit']:
  br=getattr(pw,engine).launch(headless=True)
  for width in [360,768,1440]:
   ctx=br.new_context(viewport={'width':width,'height':900})
   ctx.route('**/*',lambda route: route.continue_() if urlsplit(route.request.url).netloc==urlsplit(b).netloc else route.abort())
   p=ctx.new_page();assert p.goto(b+'/').status==200;assert p.locator('.property-card').count()==12
   p.screenshot(path=str(dest/f'{PROFILE}-{engine}-{width}-catalog.png'));p.get_by_placeholder('Название ЖК').fill('Тестовый ЖК 1');p.get_by_role('button',name='Показать').click();p.locator('.property-card a').first.click();p.locator('#forma').wait_for();p.locator('#carouselExampleIndicators .carousel-item.active img').wait_for();p.go_back();assert 'name_text=' in p.url;p.goto(b+'/form/');assert p.locator('input[name=consent]').count()==1
   results.append({'engine':engine,'width':width,'catalog':True,'detail':True,'back':True,'form':True});ctx.close()
  br.close()
(REPORT_DIR/('browser-'+PROFILE+'.json')).write_text(json.dumps(results,indent=2));print('browser combinations:',len(results))
