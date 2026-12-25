"""Click the real local UI, block all remote requests and query only synthetic, unique intent."""
from public_target import HOST,BASE,PROJ
from pathlib import Path
from datetime import datetime,timedelta,timezone,date
from urllib.parse import urlsplit
from playwright.sync_api import sync_playwright
import uuid,subprocess,json
root=Path(__file__).resolve().parents[2]; dest=root/'reports/integrated-ui-review';dest.mkdir(exist_ok=True)
def sql(q):
 assert q.startswith('select ')
 return subprocess.check_output(['docker','compose','-p',PROJ,'exec','-T','db','psql','-XAt','-v','ON_ERROR_STOP=1','-U','postgres','-d','estate','-c',q],cwd=root,text=True,encoding='utf8').strip()
assert sql("select count(*) from import_batch")=='0'
today=datetime.now(timezone(timedelta(hours=3))).date();d=(today.replace(day=28)+timedelta(days=7)).replace(day=3)
expected=d.strftime('%d/%m/%Y')+' 14:40'; result=[]
with sync_playwright() as pw:
 for eng in ('chromium','webkit'):
  br=getattr(pw,eng).launch()
  for w in (360,1440):
   for path in ('/form/','/1001/'):
    ctx=br.new_context(viewport={'width':w,'height':850},locale='ru-RU',timezone_id='America/Los_Angeles');page=ctx.new_page();page.set_default_timeout(6500);outside=[];errors=[]
    def route(r):
     if urlsplit(r.request.url).netloc==HOST:r.continue_()
     else:outside.append(urlsplit(r.request.url).hostname);r.abort()
    ctx.route('**/*',route);page.on('pageerror',lambda e:errors.append(str(e)))
    assert page.goto(BASE+path).status==200;form=page.locator('form#forma');inp=form.locator('input[name=time_of_calling]');assert inp.count()==1 and inp.is_visible()
    if path=='/1001/':page.locator('a[href="#forma"]').click();page.wait_for_url('**/#forma')
    trigger=form.get_by_role('button',name='Открыть календарь');trigger.click();dialog=page.get_by_role('dialog');assert dialog.is_visible()
    nav=dialog.get_by_role('button',name='Вперёд');nav.click();dialog.get_by_role('button',name='Назад').click();nav.click()
    head=dialog.get_by_role('button',name='Выбрать месяц или год');head.click();head.click()
    dialog.get_by_role('button',name=str(d.year),exact=True).click()
    month=['Январь','Февраль','Март','Апрель','Май','Июнь','Июль','Август','Сентябрь','Октябрь','Ноябрь','Декабрь'][d.month-1]
    dialog.get_by_role('button',name=month,exact=True).click()
    day=dialog.locator('[data-date="'+d.isoformat()+'"]');day.focus();day.press('ArrowRight');assert page.evaluate('document.activeElement.dataset.date')==(d+timedelta(days=1)).isoformat()
    day.click();box=dialog.bounding_box();assert box['x']>=0 and box['x']+box['width']<=w+1 and box['y']>=0 and box['y']+box['height']<=851
    if path=='/form/':page.screenshot(path=str(dest/f'calendar-{eng}-{w}-days.png'))
    dialog.get_by_role('button',name='Перейти к выбору времени').click();dialog.get_by_role('button',name='Выбрать часы').click();dialog.locator('[data-hour="14"]').click()
    dialog.get_by_role('button',name='Выбрать минуты').click();dialog.locator('[data-minute="40"]').click()
    dialog.get_by_role('button',name='Прибавить минуту').click();dialog.get_by_role('button',name='Убавить минуту').click()
    if path=='/form/':page.screenshot(path=str(dest/f'calendar-{eng}-{w}-clock.png'))
    dialog.get_by_role('button',name='Готово').click();assert not dialog.count() and inp.input_value()==expected;trigger.click();page.keyboard.press('Escape');assert not dialog.count()
    for k,v in {'name':'Синтетика','lastname':'Пример','middle_name':'Иванович','phone_number':'+79990000001','from_email':'test@example.invalid'}.items():form.locator('[name='+k+']').fill(v)
    key=str(uuid.UUID(form.locator('[name=intent]').input_value()));form.locator('label[for=customControlValidation1]').click();assert form.locator('[name=consent]').is_checked()
    with page.expect_response(lambda r:r.request.method=='POST' and urlsplit(r.url).netloc==HOST) as response:form.get_by_role('button',name='Отправить').click()
    assert response.value.status in (302,303);page.get_by_text('Форма была отправлена!',exact=True).wait_for()
    got=sql("select to_char(time_of_calling at time zone 'UTC','YYYY-MM-DD HH24:MI') from lead where intent='"+key+"'")
    assert got==d.isoformat()+' 11:40' and not outside and not errors
    result.append(dict(engine=eng,width=w,path=path,checked_date=d.isoformat(),stored_utc=got,month_year_grid=True,hour_minute_buttons=True,escape=True,one_visible_input=True,post_redirect=response.value.status));ctx.close()
  br.close()
(dest/'calendar.json').write_text(json.dumps(result,indent=2),'utf8');print('PASS: 8 interactive calendars, 8 real loopback form submissions, 8 UTC database verifications')
