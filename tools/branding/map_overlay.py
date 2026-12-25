from pathlib import Path
import json,shutil,re,os,html
ROOT=Path(__file__).resolve().parents[2]
def attach(d,mode,origin,keyfile=None):
 if mode=='disabled':return
 assert mode in ('mock','yandex')
 cfg={'mode':mode}
 if mode=='yandex':
  # This is ONLY offline preparation on the owner's PC, not activation. A browser key is necessarily visible in a deployed browser.
  allowed=Path(os.environ['LOCALAPPDATA'])/'KrasnodarMigration'/'branding'/'keys'
  key=Path(keyfile);assert key.resolve().is_relative_to(allowed.resolve()) and not key.is_symlink() and key.stat().st_size<=512
  k=key.read_text('utf-8-sig').strip();assert re.fullmatch(r'[A-Za-z0-9._-]{8,128}',k);cfg['browserKey']=k
 pub=d/'public';pub.mkdir(exist_ok=True)
 for name in ['map-main.js','map-frame.js']+(['ymaps-mock.js'] if mode=='mock' else []):shutil.copyfile(Path(__file__).parent/'assets'/name,pub/name)
 # Data-only JSON, validated key characters; never expose server, SMTP or SSH credentials.
 (pub/'map-frame.html').write_text('<!doctype html><html lang="ru"><meta charset="utf-8"><title>Карта ЖК</title><style>html,body{margin:0;font:14px system-ui}#canvas{height:275px;background:#ece9e1}#state{padding:.5em}</style><body data-state="idle"><p id="state" role="status"></p><div id="canvas" hidden></div><script type="application/json" id="map-config">'+json.dumps(cfg,ensure_ascii=True)+'</script><script defer src="/integrations/map-frame.js"></script></body></html>',encoding='utf8')
 tpl=d/'templates/detail.html';s=tpl.read_text('utf8');pattern=r'<div id="map"[^>]*>Карта отключена в локальном режиме\\.\s*<span[^>]*></span></div>'
 # Preserve the address even before JS runs, when the key is absent or if the provider refuses the request.
 block='''<section id="estate-map-widget" th:data-public-address="${b.address_text}"><p>Адрес: <span th:text="${b.address_text}"></span></p><button type="button" class="view-map">Показать карту</button><div class="map-slot"></div><noscript>Для интерактивной карты необходим JavaScript.</noscript></section><script defer src="/integrations/map-main.js"></script>'''
 old='<div id="map" class="m-0 p-0">Карта отключена в локальном режиме. <span th:text="${b.address_text}"></span></div>'
 assert old in s;tpl.write_text(s.replace(old,block,1),'utf8')
 nginx=(d/'proxy.conf').read_text('utf8')
 # Outbound connections are only in the isolated viewer document. Never relax CSP on the parent or form.
 providers=" https://api-maps.yandex.ru https://yastatic.net https://*.maps.yandex.net" if mode=='yandex' else ''
 csp="default-src 'none'; script-src 'self'"+providers+"; style-src 'self' 'unsafe-inline'; img-src 'self' data:"+providers+"; connect-src 'self'"+providers+"; font-src 'self' data:; form-action 'none'; object-src 'none'; base-uri 'none'; frame-ancestors 'self'"
 loc='''location ^~ /integrations/ {
   alias /brand-public/;
   autoindex off;
   types { text/html html; application/javascript js; }
   add_header X-Content-Type-Options nosniff always;
   add_header Referrer-Policy strict-origin-when-cross-origin always;
   add_header Cache-Control "no-store" always;
   add_header Content-Security-Policy "'''+csp+'''" always;
  }
  '''
 needle='location / { sub_filter_types';assert needle in nginx;(d/'proxy.conf').write_text(nginx.replace(needle,loc+needle,1),'utf8')
