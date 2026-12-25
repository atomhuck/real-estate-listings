"""Quick no-app browser contract for generated viewer CSP. Actual app-edge test is separate."""
from pathlib import Path
import tempfile,json,threading,sys,re,os
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from urllib.parse import urlsplit
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tools/branding'))
from prepare_production import prepare
from playwright.sync_api import sync_playwright,expect
os.environ.setdefault('PLAYWRIGHT_BROWSERS_PATH',str(Path(os.environ['LOCALAPPDATA'])/'KrasnodarMigration'/'release-20261225'/'tools-cache'/'playwright'))
with tempfile.TemporaryDirectory(prefix='estate-map-csp-test-') as d:
 p=Path(d).resolve();(p/'owner-branding.json').write_text(json.dumps({'canonical_origin':'https://estate.invalid:18571','contact_label':'Тест','public_email':'test@example.invalid','map_mode':'mock'},ensure_ascii=False),'utf8')
 brand=prepare(p,True);pub=brand/'public';conf=(brand/'map-edge.conf').read_text('utf8')
 csp=re.search(r'add_header Content-Security-Policy "(.*?)" always;',conf).group(1)
 class Handler(BaseHTTPRequestHandler):
  def log_message(self,*_):pass
  def do_GET(self):
   path=urlsplit(self.path).path
   if path=='/':
    data=b'<section id="estate-map-widget" data-public-address="45.02, 39.01"><button type="button">Map</button><div class="map-slot"></div></section><script defer src="/integrations/map-main.js"></script><form><input name="name"></form>'
    content='text/html';policy="default-src 'self'; style-src 'self' 'unsafe-inline'; frame-src 'self'; script-src 'self'"
   elif path in ('/integrations/map-frame.html','/integrations/map-main.js','/integrations/map-frame.js','/integrations/ymaps-mock.js'):
    f=pub/path.split('/')[-1];data=f.read_bytes();content='text/html' if f.suffix=='.html' else 'application/javascript';policy=csp if f.suffix=='.html' else None
   else:self.send_error(404);return
   self.send_response(200);self.send_header('Content-Type',content);self.send_header('X-Content-Type-Options','nosniff')
   if policy:self.send_header('Content-Security-Policy',policy)
   self.end_headers();self.wfile.write(data)
 server=ThreadingHTTPServer(('127.0.0.1',0),Handler)
 t=threading.Thread(target=server.serve_forever,daemon=True);t.start()
 base='http://127.0.0.1:'+str(server.server_port)
 try:
  external=[];passed=[]
  with sync_playwright() as pw:
   for engine in ('chromium','webkit'):
    browser=getattr(pw,engine).launch();ctx=browser.new_context()
    def guard(r):
     if r.request.url.startswith(base+'/'):r.continue_()
     else:external.append(True);r.abort()
    ctx.route('**/*',guard)
    page=ctx.new_page();page.goto(base+'/');page.get_by_role('button',name='Map').click()
    frame=page.frame_locator('iframe');expect(frame.locator('body')).to_have_attribute('data-state','ready')
    f=page.locator('iframe').element_handle().content_frame()
    assert f.evaluate("() => {try{return !!parent.document.documentElement}catch(e){return false}}") is False
    assert frame.locator('#canvas').get_attribute('data-fixture-marker')=='45.02,39.01'
    browser.close();passed.append(engine)
  assert not external
  (ROOT/'reports/production-branding-viewer-contract.json').write_text(json.dumps({'synthetic_loopback_http_contract':True,'engines':passed,'opaque_viewer_parent_access_refused':True,'map_mock_marker_rendered':True,'external_attempts':len(external),'live_sdk_verified':False},indent=2))
  print('PASS Chromium/WebKit generated mock viewer CSP + opaque sandbox; local HTTP harness only.')
 finally:server.shutdown();server.server_close()
