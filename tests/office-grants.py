from pathlib import Path
import os,json,secrets,datetime,re
from playwright.sync_api import sync_playwright
d=Path(__file__).resolve().parents[1]
from office_lab import fixture
base,pw=fixture(d)
u='qa-reader-'+datetime.datetime.now().strftime('%H%M%S%f');g='Только просмотр '+u;newpw=secrets.token_urlsafe(27)
def login(b,user,pwd):
 c=b.new_context(viewport={'width':390,'height':844});c.route('**/*',lambda r:r.continue_() if r.request.url.startswith(base+'/') else r.abort());p=c.new_page();p.set_default_timeout(7000)
 p.goto(base+'/admin/');p.locator('[name=username]').fill(user);p.locator('[name=password]').fill(pwd);p.get_by_role('button',name='Войти',exact=True).click();p.wait_for_url('**/admin/');return p
def save(p, name='Сохранить'):
 with p.expect_navigation(wait_until='domcontentloaded'):
  p.get_by_role('button',name=name,exact=True).click()
with sync_playwright() as pl:
 b=pl.webkit.launch();o=login(b,'local-owner',pw);o.goto(base+'/admin/staff/group/0/');o.get_by_label('Название группы').fill(g);o.get_by_text('Отдельные разрешения',exact=True).click();o.locator('[name=capabilities][value=CAT_VIEW]').check();save(o)
 o.goto(base+'/admin/staff/user/0/');o.locator('[name=username]').fill(u);o.locator('[name=password]').fill(newpw);o.get_by_label(g,exact=True).check();o.get_by_text('Отдельные разрешения',exact=True).click();o.locator('[name=capabilities][value=LEAD_VIEW]').check();save(o)
 p=login(b,u,newpw)
 for path in ['/admin/','/admin/catalog/','/admin/catalog/1/','/admin/leads/']:
  assert p.goto(base+path).status==200;assert p.evaluate('document.documentElement.scrollWidth <= innerWidth+1');assert p.locator('a[href="/admin/staff/"]').count()==0
 p.goto(base+'/admin/catalog/');assert not p.get_by_role('link',name='＋ Добавить ЖК',exact=True).count(); token=p.locator('[name=_csrf]').first.input_value()
 for path in ['/admin/catalog/0/','/admin/catalog/selection/','/admin/leads/add/','/admin/staff/','/admin/staff/history/']:
  assert p.request.get(base+path).status==403,(path,'GET')
 for path in ['/admin/catalog/1/','/admin/catalog/1/children','/admin/catalog/1/delete','/admin/catalog/selection/delete','/admin/leads/1/','/admin/leads/1/retry','/admin/leads/1/delete','/admin/staff/account']:
  assert p.request.post(base+path,form={'_csrf':token}).status==403,(path,'POST')
 p.goto(base+'/admin/catalog/1/');assert p.locator('[name=name_text]').is_disabled()
 o.goto(base+'/admin/staff/');o.get_by_role('link',name=g,exact=True).click();o.get_by_text('Отдельные разрешения',exact=True).click();o.locator('[name=capabilities][value=CAT_VIEW]').uncheck();save(o)
 lost=p.request.get(base+'/admin/catalog/',max_redirects=0);assert lost.status in (302,403),(lost.status,lost.url);assert lost.status!=302 or '/login' in lost.headers.get('location','')
 p=login(b,u,newpw);assert p.request.get(base+'/admin/catalog/').status==403;assert p.request.get(base+'/admin/leads/').status==200
 o.goto(base+'/admin/staff/');o.get_by_role('link',name=u,exact=True).click();o.locator('[name=enabled]').uncheck();save(o)
 o.goto(base+'/admin/staff/');o.get_by_role('link',name=u,exact=True).click();o.locator('[name=confirm]').check();save(o,'Удалить сотрудника')
 o.goto(base+'/admin/staff/');o.get_by_role('link',name=g,exact=True).click();o.locator('[name=confirm]').check();save(o,'Удалить группу')
 b.close()
print('PASS: WebKit mobile. Individual + inherited read-only permissions; 4 allowed reads, 5 denied GETs, 8 denied writes; model controls hidden/disabled; group revocation invalidates existing session and new login loses catalog access.')
