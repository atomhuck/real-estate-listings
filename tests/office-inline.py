from pathlib import Path
import os,datetime,re
from playwright.sync_api import sync_playwright
d=Path(__file__).resolve().parents[1]
from office_lab import fixture
base,pw=fixture(d)
with sync_playwright() as pl:
 b=pl.webkit.launch();p=b.new_page(viewport={'width':390,'height':844});p.set_default_timeout(7000);p.route('**/*',lambda r:r.continue_() if r.request.url.startswith(base+'/') else r.abort())
 p.goto(base+'/admin/');p.locator('[name=username]').fill('local-owner');p.locator('[name=password]').fill(pw);p.get_by_role('button',name='Войти',exact=True).click();p.wait_for_url('**/admin/')
 p.goto(base+'/admin/catalog/0/');tag='Условный комплекс '+datetime.datetime.now().strftime('%H%M%S%f')
 for k,v in {'name_text':tag,'builder':'Тест','price':'1000','layout_text':'Студии','address_text':'Набережная, 1'}.items():p.locator('[name='+k+']').first.fill(v)
 sec=p.locator('section#layout');sec.locator('summary').click()
 for n in range(2):
  f=sec.locator('form:not([data-staged])');f.locator('[name=rooms]').fill(str(n));f.locator('[name=total_area]').fill(str(24+n));f.locator('[name=price]').fill('от 110000');f.locator('.actions button').first.click()
 assert sec.locator('form[data-staged]').count()==2
 with p.expect_navigation(wait_until='domcontentloaded'):p.get_by_role('button',name='Сохранить карточку',exact=True).click()
 bid=re.search('/catalog/(\\d+)/',p.url).group(1);assert bid!='0';assert p.locator('section#layout input[name=child]:not([value="0"])').count()==2
 p.locator('section#layout .inline-form').first.locator('[name=total_area]').fill('37')
 with p.expect_navigation(wait_until='domcontentloaded'):p.get_by_role('button',name='Сохранить карточку',exact=True).click()
 assert p.locator('section#layout .inline-form').first.locator('[name=total_area]').input_value()=='37'
 p.locator('details.danger-zone summary').click();p.on('dialog',lambda a:a.accept())
 with p.expect_navigation(wait_until='domcontentloaded'):p.get_by_role('button',name='Удалить ЖК',exact=True).click()
 assert p.request.get(base+'/'+bid+'/').status==404
 b.close()
print('PASS: WebKit mobile staged two inlines on create; one primary save persisted the parent + both children atomically; primary save on edit persisted an inline change; confirmed removal.')
