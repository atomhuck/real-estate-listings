from pathlib import Path
import os,json,secrets,datetime,re
from playwright.sync_api import sync_playwright
d=Path(__file__).resolve().parents[1]
from office_lab import fixture
base,pw=fixture(d)
u='qa-profile-'+datetime.datetime.now().strftime('%H%M%S%f');p1=secrets.token_urlsafe(27);p2=secrets.token_urlsafe(27)
def nav(p,button):
 with p.expect_navigation(wait_until='domcontentloaded'):button.click()
def login(ctx,user,pwd):
 p=ctx.new_page();p.goto(base+'/login');p.get_by_label('Имя пользователя').fill(user);p.get_by_label('Пароль',exact=True).fill(pwd);nav(p,p.get_by_role('button',name='Войти'));return p
with sync_playwright() as pl:
 b=pl.chromium.launch();a=b.new_context(viewport={'width':1366,'height':920},locale='ru-RU'); a.route('**/*',lambda r:r.continue_() if r.request.url.startswith(base+'/') else r.abort())
 o=login(a,'local-owner',pw)
 for old,final in [('/admin/auth/user/add/','/admin/staff/user/0/'),('/admin/auth/group/add/','/admin/staff/group/0/'),('/admin/newbuildings/building/1/history/','/admin/catalog/1/history/'),('/admin/newbuildings/person/add/','/admin/leads/add/')]:
  assert o.goto(base+old).status==200;assert o.url.endswith(final)
 o.goto(base+'/admin/staff/user/0/');o.locator('[name=username]').fill(u);o.locator('[name=password]').fill(p1);o.locator('[name=roles][value=EDITOR]').check();nav(o,o.get_by_role('button',name='Сохранить',exact=True))
 c=b.new_context();c.route('**/*',lambda r:r.continue_() if r.request.url.startswith(base+'/') else r.abort())
 p=login(c,u,p1);p.goto(base+'/admin/profile/');p.locator('[name=currentPassword]').fill('not-the-current-password');p.locator('[name=password]').fill(p2);p.locator('[name=confirmation]').fill(p2);nav(p,p.get_by_role('button',name='Изменить пароль'));assert p.get_by_role('heading',name='Не удалось выполнить действие').count()
 p.goto(base+'/admin/profile/');p.locator('[name=currentPassword]').fill(p1);p.locator('[name=password]').fill(p2);p.locator('[name=confirmation]').fill(p2);nav(p,p.get_by_role('button',name='Изменить пароль'));assert '/login' in p.url
 other=b.new_context();oldlogin=login(other,u,p1);assert 'error' in oldlogin.url
 newlogin=login(other,u,p2);assert newlogin.url.endswith('/admin/')
 # Catalog row history accessible to editor; private lead history stays protected.
 assert newlogin.goto(base+'/admin/catalog/1/history/').status==200;assert newlogin.request.get(base+'/admin/leads/1/history/').status==403
 o.goto(base+'/admin/staff/');o.get_by_role('link',name=u,exact=True).click();o.locator('[name=enabled]').uncheck();nav(o,o.get_by_role('button',name='Сохранить',exact=True))
 o.goto(base+'/admin/staff/');o.get_by_role('link',name=u,exact=True).click();o.locator('[name=confirm]').check();nav(o,o.get_by_role('button',name='Удалить сотрудника'))
 # Only delete synthetic rows created here, never existing fixtures.
 ids=[];tag=u.removeprefix('qa-profile-')
 for n in range(2):
  o.goto(base+'/admin/leads/add/')
  for k,v in {'lastname':'Удаление'+tag,'name':'Учебный','middle_name':'Тест','from_email':'qa@example.invalid'}.items():o.locator('[name='+k+']').fill(v)
  nav(o,o.get_by_role('button',name='Создать обращение'));ids.append(re.search('/leads/(\\d+)/',o.url).group(1))
 o.goto(base+'/admin/leads/');o.locator('[name=q]').fill('Учебный Удаление'+tag);nav(o,o.get_by_role('button',name='Применить'));assert o.locator('tbody tr').count()==2
 o.locator('[data-select-page]').check();nav(o,o.get_by_role('button',name='Удалить выбранные…'));assert o.locator('input[name=ids]').count()==2
 o.locator('[name=confirm]').check();nav(o,o.get_by_role('button',name='Удалить выбранные обращения'));assert all(o.request.get(base+'/admin/leads/'+i+'/').status==404 for i in ids)
 b.close()
print('PASS: 4 Django admin bookmark mappings, profile and password change, incorrect current/old password rejected, exact object histories with role checks, multiword reverse-order search and two-step bulk deletion of two synthetic leads.')
