"""Actual browser acceptance for an isolated production-profile *synthetic* HTTPS fixture.
Never resolves real public hosts. No external SDK request; optional synthetic POST requires explicit flag.
"""
from pathlib import Path
from urllib.parse import urlsplit
import argparse,json,os,re,socket,socketserver,select,threading,atexit
from playwright.sync_api import sync_playwright,expect
ROOT=Path(__file__).resolve().parents[1]
def main(base,building,submit):
 u=urlsplit(base)
 assert u.scheme=='https' and u.hostname and u.hostname.endswith('.invalid') and u.port and 1024<=u.port<=65535 and u.path=='' and not u.query and not u.fragment
 assert building>0
 base_ok=f'https://{u.hostname}:{u.port}'
 assert base==base_ok
 browsers=Path(os.environ['LOCALAPPDATA'])/'KrasnodarMigration'/'release-20261225'/'tools-cache'/'playwright'
 os.environ.setdefault('PLAYWRIGHT_BROWSERS_PATH',str(browsers))
 external=[];checks=[];post_count=0;page_errors=[]
 def guard(route):
  v=urlsplit(route.request.url)
  if v.scheme in ('data','blob'):route.continue_()
  elif v.scheme=='https' and v.hostname==u.hostname and v.port==u.port:route.continue_()
  else:external.append(v.hostname or v.scheme);route.abort()
 # Local blind CONNECT relay: exact synthetic hostname only, TCP connects to loopback
 # regardless of OS DNS/proxy and preserves the browser SNI/Host. No TLS MITM.
 rejected=[]
 class Relay(socketserver.BaseRequestHandler):
  def handle(self):
   self.request.settimeout(10);data=b''
   while b'\r\n\r\n' not in data and len(data)<8192:
    part=self.request.recv(4096)
    if not part:return
    data+=part
   head,_,tail=data.partition(b'\r\n\r\n')
   line=head.split(b'\r\n',1)[0].decode('ascii','replace').split()
   if len(line)<3 or line[0]!='CONNECT' or line[1].lower()!=f'{u.hostname}:{u.port}':
    rejected.append(True);self.request.sendall(b'HTTP/1.1 403 Forbidden\r\nContent-Length: 0\r\n\r\n');return
   with socket.create_connection(('127.0.0.1',u.port),timeout=10) as upstream:
    self.request.sendall(b'HTTP/1.1 200 Connection Established\r\n\r\n')
    if tail:upstream.sendall(tail)
    self.request.settimeout(None);upstream.settimeout(None)
    peers=(self.request,upstream)
    try:
     while True:
      rr,_,_=select.select(peers,[],[],60)
      if not rr:return
      for src in rr:
       data=src.recv(65536)
       if not data:return
       (upstream if src is self.request else self.request).sendall(data)
    except (OSError,ConnectionError):return
 class RelayServer(socketserver.ThreadingTCPServer):
  daemon_threads=True
  allow_reuse_address=True
 relay=RelayServer(('127.0.0.1',0),Relay)
 threading.Thread(target=relay.serve_forever,daemon=True).start()
 atexit.register(relay.server_close)
 with sync_playwright() as pw:
  browser=pw.chromium.launch(proxy={'server':'http://127.0.0.1:'+str(relay.server_address[1])},args=['--disable-background-networking','--disable-quic'])
  for width in (360,1440):
   context=browser.new_context(viewport={'width':width,'height':860},locale='ru-RU',ignore_https_errors=True)
   context.route('**/*',guard)
   def newpage():
    p=context.new_page();p.set_default_timeout(10000);p.on('pageerror',lambda _:page_errors.append(True));return p
   p=newpage()
   for path in ('/','/form/',f'/{building}/'):
    response=p.goto(base+path+'?canonical_probe=yes')
    assert response and response.status==200
    assert p.locator('link[rel=canonical]').count()==1
    assert p.locator('link[rel=canonical]').get_attribute('href')==base+path
    assert p.locator('.production-contacts').count()==1
    assert p.locator('.production-contacts a').count()>=1
    for link in p.locator('.production-contacts a').all():
     href=link.get_attribute('href');assert href and (href.startswith('tel:+') or href.startswith('mailto:') or href.startswith('https://wa.me/'))
    assert p.evaluate('document.documentElement.scrollWidth <= innerWidth+2'),('horizontal overflow',width,path)
   csp=response.headers.get('content-security-policy','')
   assert 'yandex.ru' not in csp and 'yastatic.net' not in csp and 'script-src' in csp
   viewer_headers={}
   def viewer_response(r):
    if urlsplit(r.url).path=='/integrations/map-frame.html':viewer_headers.update(r.headers)
   p.on('response',viewer_response)
   p.get_by_role('button',name='Показать карту').click()
   assert p.locator('#estate-map-widget iframe').get_attribute('sandbox')=='allow-scripts'
   frame=p.frame_locator('#estate-map-widget iframe')
   expect(frame.locator('body')).to_have_attribute('data-state','ready')
   expect(frame.locator('#canvas')).to_be_visible()
   assert frame.locator('#canvas').get_attribute('data-fixture-marker') is not None
   c=viewer_headers.get('content-security-policy','')
   assert "sandbox allow-scripts" in c and "frame-ancestors 'self'" in c and "connect-src 'none'" in c and 'yandex.ru' not in c
   assert viewer_headers.get('x-content-type-options')=='nosniff'
   frame_obj=p.locator('#estate-map-widget iframe').element_handle().content_frame()
   assert frame_obj.evaluate("() => {try {return !!parent.document.documentElement} catch(e){return false}}") is False
   p.close()
   checks.append({'width':width,'canonical_three_routes':True,'public_contacts':True,'mock_map_rendered':True,'opaque_viewer_csp':True,'parent_csp_not_relaxed':True})
   for mode in ('sdk-error','sdk-hang'):
    p=newpage()
    p.route('**/integrations/ymaps-mock.js',lambda route:route.abort() if mode=='sdk-error' else route.fulfill(status=200,content_type='application/javascript',body='window.ymaps={ready:()=>{}};'))
    p.goto(base+f'/{building}/')
    p.get_by_role('button',name='Показать карту').click()
    frame=p.frame_locator('#estate-map-widget iframe')
    expect(frame.locator('body')).to_have_attribute('data-state','unavailable',timeout=9000)
    expect(frame.locator('#canvas')).not_to_be_visible()
    f=p.locator('form#forma')
    expect(f.locator('[name=name]')).to_be_visible()
    f.locator('[name=name]').fill('Синтетика')
    f.locator('label[for=customControlValidation1]').click()
    assert f.locator('[name=consent]').is_checked() and f.locator('button[type=submit]').is_enabled()
    if submit and width==360 and mode=='sdk-hang':
     for k,v in {'name':'Синтетика','lastname':'Пример','middle_name':'Тест','phone_number':'+79990000001','from_email':'test@example.invalid'}.items():f.locator('[name='+k+']').fill(v)
     f.locator('button[type=submit]').click()
     p.get_by_text('Форма была отправлена!',exact=True).wait_for(timeout=10000)
     post_count+=1
    checks.append({'width':width,'failure':mode,'fallback_visible':True,'form_edit_and_consent_work':True,'actual_synthetic_post':submit and width==360 and mode=='sdk-hang'})
    p.close()
   context.close()
  context=browser.new_context(viewport={'width':360,'height':860},java_script_enabled=False,ignore_https_errors=True)
  context.route('**/*',guard)
  p=context.new_page();p.goto(base+f'/{building}/')
  assert p.locator('#estate-map-widget').is_visible() and p.locator('#estate-map-widget iframe').count()==0
  assert p.locator('noscript').count()>=1 and p.locator('form#forma').is_visible()
  checks.append({'width':360,'javascript_disabled':True,'address_and_form_available':True,'iframe_not_loaded':True})
  context.close();browser.close()
 relay.shutdown();relay.server_close()
 assert not external and not page_errors,(len(external),len(page_errors))
 result={'synthetic_https_fixture_only':True,'browser':'chromium','checks':checks,'page_errors':len(page_errors),'external_attempts':len(external),'actual_synthetic_posts':post_count,'live_yandex_sdk_verified':False,'local_blind_connect_relay':True,'nonfixture_connect_rejected':len(rejected)}
 (ROOT/'reports/production-branding-browser.json').write_text(json.dumps(result,indent=2))
 print('PASS: selected local HTTPS mock map with ready/error/hang/no-JS; canonical/contact; form independent; no external attempts.')
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('base');p.add_argument('--building-id',type=int,default=1);p.add_argument('--allow-synthetic-submit',action='store_true');a=p.parse_args();main(a.base,a.building_id,a.allow_synthetic_submit)
