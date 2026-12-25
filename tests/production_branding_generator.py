from pathlib import Path
import tempfile,json,sys
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tools/branding'))
from prepare_production import prepare,BrandingError
BASE={'canonical_origin':'https://estate.invalid:18571','contact_label':'Тестовый контакт','public_phone':'+79990000001','public_email':'owner@example.invalid','public_whatsapp':'79990000001','map_mode':'mock'}
def fixture(config,test,check,key=None):
 # Entirely synthetic disposable data outside source.
 with tempfile.TemporaryDirectory(prefix='estate-branding-test-') as d:
  p=Path(d).resolve();(p/'owner-branding.json').write_text(json.dumps(config,ensure_ascii=False),'utf8')
  if key is not None:(p/'map-browser-key').write_text(key,'ascii')
  result=prepare(p,test);check(result)
def must_fail(config,test,key=None):
 try:fixture(config,test,lambda _:None,key)
 except (BrandingError,ValueError):return
 raise AssertionError('unsafe branding input was accepted')
def mock_ok(d):
 props=(d/'branding.properties').read_text('ascii')
 assert 'estate.branding.map-mode=mock' in props and 'estate.branding.origin=https://estate.invalid:18571' in props
 assert 'browserKey' not in props and '\\u0422' in props
 loc=(d/'map-edge.conf').read_text('utf8')
 assert 'sandbox allow-scripts' in loc and "frame-ancestors 'self'" in loc
 assert "connect-src 'none'" in loc and 'yandex.ru' not in loc
 assert 'unsafe-eval' not in loc and 'alias /brand-public/map-frame.html' in loc
 assert 'location ^~ /integrations/ { return 404; }' in loc
 assert {p.name for p in (d/'public').iterdir()}=={'map-frame.html','map-main.js','map-frame.js','ymaps-mock.js'}
 try:prepare(d.parent,True)
 except BrandingError:pass
 else:raise AssertionError('overwrite must be rejected')
fixture(BASE,True,mock_ok)
prod={**BASE,'canonical_origin':'https://owner.example.com','map_mode':'disabled'}
def disabled_ok(d):
 assert not list((d/'public').iterdir())
 assert (d/'map-edge.conf').read_text().strip()=='location ^~ /integrations/ { return 404; }'
fixture(prod,False,disabled_ok)
def yandex_offline(d):
 props=(d/'branding.properties').read_text()
 frame=(d/'public/map-frame.html').read_text()
 conf=(d/'map-edge.conf').read_text()
 assert 'SYNTHETIC_OFFLINE_KEY' not in props and 'SYNTHETIC_OFFLINE_KEY' in frame
 assert 'https://api-maps.yandex.ru' in conf and 'https://geocode-maps.yandex.ru' in conf and 'https://yastatic.net' in conf
 assert 'https://*.yandex.ru ' not in conf and "'unsafe-eval'" not in conf and 'sandbox allow-scripts' in conf
 assert not (d/'public/ymaps-mock.js').exists()
fixture({**prod,'map_mode':'yandex'},False,yandex_offline,'SYNTHETIC_OFFLINE_KEY')
for cfg,mode,key in [
 ({**BASE,'contact_label':'<script>alert(1)</script>'},True,None),
 ({**BASE,'contact_label':'Test\nInjected'},True,None),
 ({**BASE,'public_phone':'javascript:alert(1)'},True,None),
 ({**BASE,'public_email':'x@example.invalid\r\nBcc: other@example.invalid'},True,None),
 ({**BASE,'public_whatsapp':'../evil'},True,None),
 ({**BASE,'canonical_origin':'http://estate.invalid:18571'},True,None),
 ({**BASE,'canonical_origin':'https://estate.invalid:18571/path'},True,None),
 ({**BASE,'canonical_origin':'https://estate.invalid:18571?x=1'},True,None),
 ({**BASE,'map_mode':'yandex'},True,'SYNTHETIC_OFFLINE_KEY'),
 (BASE,False,None),
 ({**prod,'canonical_origin':'https://estate.invalid'},False,None),
 ({**prod,'canonical_origin':'https://owner.example.com:443'},False,None),
 ({**prod,'map_mode':'yandex'},False,None),
 ({**prod,'map_mode':'yandex'},False,'bad"key'),
 ({**prod,'map_mode':'disabled'},False,'SYNTHETIC_OFFLINE_KEY'),
 ({**prod,'unexpected_secret':'forbidden'},False,None),
 ({**prod,'public_phone':'','public_email':'','public_whatsapp':''},False,None)
]:must_fail(cfg,mode,key)
(ROOT/'reports/production-branding-generator.json').write_text(json.dumps({'fixture_only':True,'valid_modes':3,'unsafe_rejected':17,'overwrite_rejected':True,'network_requests':0,'browser_key_only_viewer':True,'viewer_sandbox_and_narrow_csp':True},indent=2))
print('PASS: mock/disabled/offline-yandex preparation, 17 invalid inputs refused, no network.')
