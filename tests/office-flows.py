from pathlib import Path
import os,json,secrets,datetime,re
from playwright.sync_api import sync_playwright
d=Path(__file__).resolve().parents[1]
from office_lab import fixture
base,pw=fixture(d)
stamp=datetime.datetime.now().strftime('%H%M%S%f');editor='qa-editor-'+stamp;manager='qa-manager-'+stamp;group='Команда '+stamp;pwd=secrets.token_urlsafe(27);result=[]
def ok(s):result.append(s);print('PASS '+s,flush=True)
def go(p,path):res=p.goto(base+path);assert res.status==200,(path,res.status);return p
def login(b,user,password):
 c=b.new_context(viewport={'width':1366,'height':900},locale='ru-RU');c.route('**/*',lambda r:r.continue_() if r.request.url.startswith(base+'/') else r.abort());p=c.new_page();p.set_default_timeout(6000);p.on('dialog',lambda a:a.accept());go(p,'/admin/');p.get_by_label('Имя пользователя').fill(user);p.get_by_label('Пароль',exact=True).fill(password);p.get_by_role('button',name='Войти').click();p.wait_for_url('**/admin/');return p
def button(p,t):p.get_by_role('button',name=t,exact=True).click()
def fill(f,vals):
 for k,v in vals.items():f.locator('[name="'+k+'"]').fill(str(v))
with sync_playwright() as pl:
 b=pl.chromium.launch();o=login(b,'local-owner',pw);ok('owner login')
 go(o,'/admin/staff/group/0/');o.get_by_label('Название группы').fill(group);o.locator('input[name=roles][value=EDITOR]').check();button(o,'Сохранить');assert o.get_by_role('link',name=group,exact=True).count()==1
 for user,role in [(editor,None),(manager,'MANAGER')]:
  go(o,'/admin/staff/user/0/');fill(o,{'username':user,'password':pwd})
  if role:o.locator(f'input[name=roles][value={role}]').check()
  else:o.get_by_label(group,exact=True).check()
  button(o,'Сохранить');assert o.get_by_role('link',name=user,exact=True).count()==1
 ok('group roles and active accounts created via browser')
 e=login(b,editor,pwd);m=login(b,manager,pwd)
 for p,deny,allow in [(e,'/admin/leads/','/admin/catalog/'),(m,'/admin/catalog/','/admin/leads/')]:
  assert p.request.get(base+deny).status==403;assert p.request.get(base+'/admin/staff/').status==403;assert p.request.get(base+allow).status==200;assert not p.locator('#sections a[href="'+deny+'"]').count()
 ok('role-specific menus and direct URL denial for editor/manager')
 go(e,'/admin/catalog/0/');fill(e.locator('form.pane').first,{'name_text':'Тест офиса '+stamp,'builder':'Учебный застройщик','address_text':'Учебная улица, 9','price':90000,'layout_text':'Студии','published':'2027-01-03T14:35:10'})
 e.locator('form.pane').first.locator('input[name=photo]').set_input_files(str(d/'tests/fixtures/fixture.png'));button(e,'Сохранить карточку');e.wait_for_url(re.compile(r'/admin/catalog/\d+/$'));bid=re.search(r'/catalog/(\d+)/',e.url).group(1);assert bid!='0'
 assert e.locator('input[name=published]').input_value()=='2027-01-03T14:35:10'
 for kind,vals in [('building_description',{'area_text':'Центр','floors':5,'type_of_house_text':'Кирпич','parking_status_text':'Есть','description':'Только синтетические данные'}),('layout',{'rooms':2,'total_area':52,'price':'от 100000'}),('building_image',{})]:
  sec=e.locator('section#'+kind);sec.locator('summary').click();f=sec.locator('details form');fill(f,vals)
  if kind=='building_image':f.locator('input[type=file]').set_input_files(str(d/'tests/fixtures/fixture.png'))
  button(f,'Добавить');assert e.locator('section#'+kind+' form input[name=child]:not([value="0"])').count()==1
 assert e.locator('section#building_description details').count()==0
 field=e.locator('section#layout .inline-form').first;field.locator('[name=price]').fill('от 110000');e.locator('[name=name_text]').fill('Карточка '+stamp);
 with e.expect_navigation(wait_until='domcontentloaded'):
  button(e,'Сохранить карточку и изменённые вложения')
 go(e,'/admin/catalog/'+bid+'/');assert e.locator('section#layout .inline-form').first.locator('[name=price]').input_value()=='от 110000'
 ok('building CRUD, publication time, cover, all inline types, one-description limit and atomic multi-form save')
 go(m,'/admin/leads/add/');fill(m,{'lastname':'Проверка-'+stamp,'name':'Учебный','middle_name':'Тестовый','phone_number':'+70000000999','from_email':'sample@example.invalid','comment_text':'Синтетическое обращение','scheduled':'2027-02-01T12:15'});button(m,'Создать обращение')
 m.wait_for_url(re.compile(r'/admin/leads/\d+/\?saved'));lid=re.search(r'/leads/(\d+)/',m.url).group(1);assert m.get_by_text('Сотрудник',exact=True).count();assert m.get_by_text('01.02.2027 · 12:15').count()
 m.locator('[name=comment_text]').fill('Комментарий изменён');button(m,'Сохранить');go(m,'/admin/leads/');fill(m,{'q':'+70000000999'});m.locator('[name=source]').select_option('MANUAL');button(m,'Применить');m.locator('tbody').get_by_role('link',name=re.compile(stamp)).click();assert m.locator('[name=comment_text]').input_value()=='Комментарий изменён'
 csrf=m.locator('input[name=_csrf]').first.input_value()
 assert m.request.post(base+'/admin/leads/'+lid+'/delete',form={'_csrf':csrf,'confirm':'yes'}).status==403
 ok('manual intake without outbox, search by phone/source, edit, Moscow time and manager delete denial')
 go(o,'/admin/leads/'+lid+'/');o.get_by_text('Удаление обращения',exact=True).click();o.locator('input[name=confirm]').check();button(o,'Удалить обращение');assert o.request.get(base+'/admin/leads/'+lid+'/').status==404
 go(e,'/admin/catalog/');fill(e,{'q':stamp});button(e,'Применить');e.locator('input[form=selection][name=ids]').check();button(e,'Удалить выбранные…');e.locator('input[name=confirm]').check();button(e,'Удалить выбранные объекты');assert e.request.get(base+'/'+bid+'/').status==404
 ok('confirmed lead deletion, selected building deletion; public card no longer available')
 go(o,'/admin/staff/');o.get_by_role('link',name=editor,exact=True).click();o.locator('[name=enabled]').uncheck();button(o,'Сохранить');assert e.request.get(base+'/admin/catalog/').status==403
 go(o,'/admin/staff/');o.get_by_role('link',name=editor,exact=True).click();o.locator('[name=confirm]').check();button(o,'Удалить сотрудника')
 go(o,'/admin/staff/');o.get_by_role('link',name=manager,exact=True).click();o.locator('[name=enabled]').uncheck();button(o,'Сохранить')
 go(o,'/admin/staff/');o.get_by_role('link',name=manager,exact=True).click();o.locator('[name=confirm]').check();button(o,'Удалить сотрудника')
 go(o,'/admin/staff/');o.get_by_role('link',name=group,exact=True).click();o.locator('[name=confirm]').check();button(o,'Удалить группу')
 go(o,'/admin/staff/history/');assert o.get_by_text('Удалена группа',exact=True).count();ok('blocking invalidates live session, user and group deletion, audit records')
 button(o,'Выйти');res=o.request.get(base+'/admin/',max_redirects=0);assert res.status in (302,303);ok('logout, anonymous admin access redirects to login')
 b.close()
(d/'reports'/'office-flows.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),'utf-8')
