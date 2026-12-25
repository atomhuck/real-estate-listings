from pathlib import Path
import os,json
from playwright.sync_api import sync_playwright
d=Path(__file__).resolve().parents[1]
src=d.parent/'release-20261225'
out=d/'reports'/'screens';out.mkdir(parents=True,exist_ok=True)
from office_lab import fixture
base,pw=fixture(d)
with sync_playwright() as pl:
 for device,width in [('desktop',1440),('mobile',390)]:
  b=pl.chromium.launch(); ctx=b.new_context(viewport={'width':width,'height':930},locale='ru-RU'); ctx.route('**/*',lambda route:route.continue_() if route.request.url.startswith(base+'/') else route.abort())
  p=ctx.new_page();err=[];p.on('pageerror',lambda e:err.append(str(e)))
  p.goto(base+'/admin/');p.get_by_label('Имя пользователя').fill('local-owner');p.get_by_label('Пароль',exact=True).fill(pw);p.get_by_role('button',name='Войти').click();p.wait_for_url('**/admin/')
  for i,url in enumerate(['','catalog/','catalog/1/','catalog/0/','leads/','staff/','staff/user/0/','staff/user/1/','staff/group/0/','staff/history/']):
   res=p.goto(base+'/admin/'+url);assert res.status==200,(url,res.status)
   assert p.locator('h1').count()==1,(url,p.title())
   assert p.evaluate('document.documentElement.scrollWidth <= innerWidth+1'),(device,url,'overflow')
   if i in (0,1,2,4,5):p.screenshot(path=str(out/f'{device}-{i}.png'))
  if device=='mobile':p.get_by_role('button',name='Разделы').click()
  p.locator('#sections').get_by_role('link',name='Жилые комплексы').click();p.get_by_placeholder('Название, адрес, застройщик или номер').fill('Тестовый ЖК 25');p.get_by_role('button',name='Применить').click();assert p.locator('tbody tr').count()==1
  assert not err,err
  b.close()
print('20 authenticated page/viewport checks passed; 2 role-aware navigation and actual filter submissions passed; no horizontal page overflow or JavaScript runtime errors.')
