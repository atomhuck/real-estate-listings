"""Actual new-owner CLI + HTTPS authentication/profile/logout on an explicitly synthetic production fixture.
No real credentials/data, no external DNS/HTTP/mail. All outputs aggregate.
"""
from pathlib import Path
import os,sys,argparse,json,re,subprocess,secrets,socket,socketserver,select,threading,atexit
from urllib.parse import urlsplit,urljoin
from playwright.sync_api import sync_playwright
ROOT=Path(__file__).resolve().parents[1]
BASE=Path(os.environ['LOCALAPPDATA'])/'KrasnodarMigration'/'production-profile-fixtures'
DB_IMAGE='sha256:0dcc9e43c1297c6a47915bf8f02a17485d7bd5915880d806f366f1c46784212e'
def out(*args):
 return subprocess.check_output(args,cwd=ROOT,stderr=subprocess.DEVNULL,text=True,encoding='utf8').strip()
def proc(args,data=None):
 return subprocess.run(args,cwd=ROOT,input=data,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
def main(project,deploy,base,image):
 assert re.fullmatch(r'krasnodar-production-test-[a-z0-9-]+',project)
 assert deploy.resolve().is_relative_to(BASE.resolve()) and not deploy.is_symlink()
 u=urlsplit(base);assert u.scheme=='https' and u.hostname.endswith('.invalid') and 18000<=u.port<=18999 and base==f'https://{u.hostname}:{u.port}'
 assert re.fullmatch('sha256:[a-f0-9]{64}',image)
 def service(name):
  ids=out('docker','ps','-q','--filter','label=com.docker.compose.project='+project,'--filter','label=com.docker.compose.service='+name).splitlines()
  assert len(ids)==1
  info=json.loads(out('docker','inspect',ids[0]))[0]
  assert info['Config']['Labels']['com.docker.compose.project']==project
  return ids[0],info
 db,di=service('db');web,wi=service('web')
 assert di['Image']==DB_IMAGE and wi['Image']==image and not di['HostConfig'].get('PortBindings')
 nets=list(di['NetworkSettings']['Networks']);assert len(nets)==1
 ni=json.loads(out('docker','network','inspect',nets[0]))[0];assert ni['Internal'] and ni['Labels']['com.docker.compose.project']==project
 secret=deploy/'secrets/app';assert secret.is_file() and not secret.is_symlink() and secret.resolve().is_relative_to(deploy.resolve())
 def q(sql):
  res=proc(['docker','exec','-i',db,'psql','-XAtq','-v','ON_ERROR_STOP=1','-U','postgres','-d','estate'],sql.encode('utf8'))
  assert res.returncode==0,'synthetic SQL assertion failed';return res.stdout.decode('utf8').strip()
 assert q('select count(*) from import_batch')=='0' and q('select count(*) from staff')=='0' and q('select count(*) from building')=='25','Require clean synthetic owner-only fixture'
 assert q("select datlocprovider::text||':'||coalesce(datlocale,'') from pg_database where datname='estate'")=='i:en-US'
 pw=secrets.token_urlsafe(32);newpw=secrets.token_urlsafe(32);owner='synthetic-production-owner'
 def ownercall(name,success):
  res=proc(['docker','run','--rm','-i','--pull','never','--network',nets[0],'--read-only','--cap-drop','ALL','--security-opt','no-new-privileges','--tmpfs','/tmp','--mount','type=bind,src='+str(secret.resolve())+',dst=/run/secrets/db_pass,readonly','--entrypoint','java',image,'-Dloader.main=ru.realestate.ProvisionNewOwner','-cp','/app/app.jar','org.springframework.boot.loader.launch.PropertiesLauncher'],('\n'.join(('NEW-OWNER',name,pw))+'\n').encode())
  assert (res.returncode==0)==success,'unexpected owner CLI decision'
 ownercall(owner,False)
 q("insert into staff(username,enabled,pass_hash) values('synthetic-historical-owner',false,null);insert into import_batch(snapshot_id) values('SYNTHETIC-PRODUCTION-PROFILE-OWNER-TEST')")
 ownercall('synthetic-historical-owner',False);ownercall(owner,True);ownercall('synthetic-repeat-owner',False)
 assert q("select count(*) from staff where username='synthetic-historical-owner' and not enabled and pass_hash is null")=='1'
 assert q("select count(*) from staff_role where role='OWNER'")=='1'
 assert q("select count(*) from audit where action='PROVISION_NEW_OWNER'")=='1'
 # Blind local-only CONNECT relay, exact reserved hostname/port, never resolves network host.
 rejected=[]
 class Relay(socketserver.BaseRequestHandler):
  def handle(self):
   self.request.settimeout(10);data=b''
   while b'\r\n\r\n' not in data and len(data)<8192:
    part=self.request.recv(4096)
    if not part:return
    data+=part
   head,_,tail=data.partition(b'\r\n\r\n');line=head.split(b'\r\n',1)[0].decode('ascii','replace').split()
   if len(line)<3 or line[0]!='CONNECT' or line[1].lower()!=f'{u.hostname}:{u.port}':
    rejected.append(True);self.request.sendall(b'HTTP/1.1 403 Forbidden\r\nContent-Length: 0\r\n\r\n');return
   with socket.create_connection(('127.0.0.1',u.port),timeout=10) as up:
    self.request.sendall(b'HTTP/1.1 200 Connection Established\r\n\r\n')
    if tail:up.sendall(tail)
    self.request.settimeout(None);up.settimeout(None)
    peers=(self.request,up)
    try:
     while True:
      rr,_,_=select.select(peers,[],[],60)
      if not rr:return
      for src in rr:
       data=src.recv(65536)
       if not data:return
       (up if src is self.request else self.request).sendall(data)
    except (OSError,ConnectionError):return
 class RelayServer(socketserver.ThreadingTCPServer):daemon_threads=True;allow_reuse_address=True
 relay=RelayServer(('127.0.0.1',0),Relay);threading.Thread(target=relay.serve_forever,daemon=True).start();atexit.register(relay.server_close)
 os.environ.setdefault('PLAYWRIGHT_BROWSERS_PATH',str(Path(os.environ['LOCALAPPDATA'])/'KrasnodarMigration'/'release-20261225'/'tools-cache'/'playwright'))
 external=[];redirects=[];page_errors=[]
 def guard(route):
  target=urlsplit(route.request.url)
  if target.scheme in ('data','blob') or target.scheme=='https' and target.hostname==u.hostname and target.port==u.port:route.continue_()
  else:external.append(True);route.abort()
 def response(r):
  loc=r.headers.get('location')
  if 300<=r.status<400 and loc:
   dest=urlsplit(urljoin(r.url,loc))
   redirects.append({'status':r.status,'secure':dest.scheme=='https','origin_ok':dest.hostname==u.hostname and dest.port==u.port,'query_preserved':dest.query=='probe=canonical'})
 try:
  with sync_playwright() as pl:
   browser=pl.chromium.launch(proxy={'server':'http://127.0.0.1:'+str(relay.server_address[1])},args=['--disable-background-networking','--disable-quic'])
   ctx=browser.new_context(ignore_https_errors=True,locale='ru-RU');ctx.route('**/*',guard)
   p=ctx.new_page();p.on('response',response);p.on('pageerror',lambda _:page_errors.append(True));p.set_default_timeout(15000)
   p.goto(base+'/admin?probe=canonical');p.wait_for_url(base+'/login')
   assert any(r['query_preserved'] for r in redirects),'canonical admin slash redirect lost query'
   def login(password,expected):
    p.locator('[name=username]').fill(owner);p.locator('[name=password]').fill(password);p.get_by_role('button',name='Войти',exact=True).click()
    p.wait_for_url(base+expected)
   login(pw,'/admin/')
   assert p.locator('h1').count()>0
   jar=[c for c in ctx.cookies(base) if c['name']=='JSESSIONID'];assert len(jar)==1 and jar[0]['secure'] and jar[0]['httpOnly'] and jar[0]['sameSite']=='Lax'
   p.goto(base+'/admin/profile/');p.locator('[name=currentPassword]').fill(pw);p.locator('[name=password]').fill(newpw);p.locator('[name=confirmation]').fill(newpw);p.get_by_role('button',name='Изменить пароль').click();p.wait_for_url(base+'/login?updated')
   login(pw,'/login?error');login(newpw,'/admin/')
   p.get_by_role('button',name='Выйти',exact=True).click();p.wait_for_url(base+'/')
   p.goto(base+'/admin/');p.wait_for_url(base+'/login')
   assert all(r['secure'] and r['origin_ok'] for r in redirects) and len(redirects)>=6
   ctx.close();browser.close()
 finally:relay.shutdown();relay.server_close()
 assert not external and not page_errors and not rejected
 assert q("select count(*) from audit where action='CHANGE_SELF_PASSWORD'")=='1'
 assert q("select count(*) from staff where username='synthetic-historical-owner' and not enabled and pass_hash is null")=='1'
 report={'synthetic_fixture_only':True,'exact_web_image':image,'exact_db_image':DB_IMAGE,'icu_en_us':True,'production_no_auto_owner':True,'nonimport_refused':True,'occupied_login_refused':True,'new_owner_created':True,'repeat_refused':True,'historical_disabled_unchanged':True,'single_owner_and_audit':True,'browser_login_https':True,'secure_httponly_samesite_lax':True,'current_password_replacement':True,'old_password_refused':True,'new_password_login':True,'logout_session_revoked':True,'all_redirects_https_same_origin':True,'redirect_count':len(redirects),'noncanonical_query_preserved':True,'external_attempts':0,'page_errors':0}
 (ROOT/'reports/production-owner-browser.json').write_text(json.dumps(report,indent=2))
 print('PASS production synthetic new-owner CLI refusals, HTTPS browser login/profile password replacement/logout, secure cookies and canonical redirects.')
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--project',required=True);p.add_argument('--deploy',required=True,type=Path);p.add_argument('--base',required=True);p.add_argument('--image',required=True);a=p.parse_args();main(a.project,a.deploy,a.base,a.image)
