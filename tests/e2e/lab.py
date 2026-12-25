from pathlib import Path
import re,os,json,time,subprocess,concurrent.futures,uuid,sys
from urllib.parse import urlsplit
import requests
from bs4 import BeautifulSoup
root=Path(__file__).resolve().parents[2]
TRACK='legacy'
FINAL_QUALIFICATION=False
REPORT_DIR=root/'reports'
REPORT_DIR.mkdir(parents=True,exist_ok=True)
def compose_cmd(project):return ['docker','compose','-p',project,'-f','compose.yaml','-f','compose.qa.yaml']
PROFILE=os.environ.get('ESTATE_LAB_PROFILE','main')
PROFILES={'main':('krasnodar-spring-demo',18625,18626),'accept-a':('krasnodar-accept-a',18437,18438),'accept-b':('krasnodar-accept-b',18439,18440)}
PROJECT,WP,MP=PROFILES[PROFILE];BASE='http://127.0.0.1:'+str(WP);MAIL='http://127.0.0.1:'+str(MP)
if PROFILE!='main' and os.environ.get('ESTATE_RUN_STAMP'):
 stamp=os.environ['ESTATE_RUN_STAMP'];assert re.fullmatch(r'[0-9]{6,12}',stamp);PROJECT+='-'+stamp
def session():
 s=requests.Session();s.trust_env=False;return s
def get(s,path,base=BASE):
 assert base in (BASE,MAIL) and path.startswith('/') and not path.startswith('//')
 return s.get(base+path,timeout=10,allow_redirects=False)
def post(s,path,fields,files=None):
 assert path.startswith('/') and not path.startswith('//')
 return s.post(BASE+path,data=fields,files=files,allow_redirects=False,timeout=15)
def csrf(resp):
 soup=BeautifulSoup(resp.content,'html.parser');return soup.select_one('input[name="_csrf"]')['value']
def form(s,path):
 r=get(s,path);assert r.status_code==200,(path,r.status_code)
 soup=BeautifulSoup(r.content,'html.parser');return {'_csrf':csrf(r),'intent':soup.select_one('input[name=intent]')['value'],'name':'Тест','lastname':'Примеров','middle_name':'Иванович','phone_number':'+79990000001','from_email':'test@example.invalid','time_of_calling':'24/12/2026 10:00','comment_text':'Синтетическое обращение','consent':'on'}
def scalar(sql):
 assert sql.lstrip().lower().startswith('select')
 return subprocess.check_output(['docker','compose','-p',PROJECT,'exec','-T','db','psql','-U','postgres','-d','estate','-At','-v','ON_ERROR_STOP=1','-c',sql],cwd=root,text=True,encoding="utf-8").strip()
def pair(path):
 s=session();fields=form(s,path)
 def one(_):
  c=session();c.cookies.update(s.cookies);return post(c,path,fields).status_code
 with concurrent.futures.ThreadPoolExecutor(2) as ex: result=list(ex.map(one,range(2)))
 assert result==[302,302],('pair',path,result)
def main():
 assert scalar("select count(*) from import_batch")=='0'
 assert scalar("select count(*) from lead where source='LEGACY_UNKNOWN'")=='0'
 s=session(); tests={}
 for path,count in [('/',12),('/?page=2',12),('/?page=0',1),('/?name_text=unknown',0),('/?price__gt=1+000&price__lt=3000',2)]:
  r=get(s,path);soup=BeautifulSoup(r.content,'html.parser');assert r.status_code==200 and len(soup.select('.property-card'))==count,(path,r.status_code,len(soup.select('.property-card')))
 tests['catalog_queries']=5
 for path,status in [('/1/',200),('/4040/',404),('/form/',200),('/robots.txt',200),('/sitemap.xml',200),('/admin/',302),('/api-auth/login/',200),('/static/lab.css',200),('/media/absent.png',404)]:
  r=get(s,path);assert r.status_code==status,(path,r.status_code)
 tests['routes']=9
 for path in ['/form/','/1/']:
  f=form(s,path);k=f.pop('_csrf');assert post(s,path,f).status_code==403;f['_csrf']=k;f.pop('consent');assert post(s,path,f).status_code==200
 tests['invalid_no_write']=4
 before_mail=get(s,'/api/v1/messages',MAIL).json()['total'];before=int(scalar("select count(*) from lead"));before_sent=int(scalar("select count(*) from notification_outbox where status='SENT'"))
 n=int(sys.argv[1]) if len(sys.argv)>1 else 100
 start=time.monotonic()
 for path in ['/form/','/1/']:
  with concurrent.futures.ThreadPoolExecutor(5) as pool:list(pool.map(pair,[path]*n))
 elapsed=time.monotonic()-start
 assert int(scalar("select count(*) from lead"))==before+2*n
 deadline=time.monotonic()+60
 while int(scalar("select count(*) from notification_outbox where status='SENT'"))<before_sent+2*n and time.monotonic()<deadline: time.sleep(.5)
 assert int(scalar("select count(*) from notification_outbox where status='SENT'"))==before_sent+2*n
 assert get(s,'/api/v1/messages',MAIL).json()['total']==before_mail+2*n
 all_delivery_s=time.monotonic()-start;assert all_delivery_s<=60,('delivery wait',all_delivery_s);tests.update(duplicate_pairs_per_route=n,created=2*n,accepted_by_trap=2*n,submit_time_s=round(elapsed,2),all_delivery_s=round(all_delivery_s,2),net='loopback-only')
 login=get(s,'/login');r=post(s,'/login',{'_csrf':csrf(login),'username':'local-owner','password':(root/'.local-secrets/bootstrap').read_text()});assert r.status_code==302 and 'error' not in r.headers.get('Location','')
 for path in ['/admin/','/admin/catalog/','/admin/catalog/1/','/admin/staff/','/admin/leads/?q=test']:assert get(s,path).status_code==200,path
 tests['owner_routes']=5
 print(json.dumps(tests));(REPORT_DIR/('e2e-'+PROFILE+'.json')).write_text(json.dumps(tests,indent=2))
if __name__=='__main__':main()
