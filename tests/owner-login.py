from pathlib import Path
import os
from playwright.sync_api import sync_playwright
d=Path(__file__).resolve().parents[1]

base='http://127.0.0.1:18565'
with sync_playwright() as pl:
 b=pl.chromium.launch();p=b.new_page();p.route('**/*',lambda r:r.continue_() if r.request.url.startswith(base+'/') else r.abort())
 p.goto(base+'/admin/');p.locator('[name=username]').fill('synthetic-new-owner');p.locator('[name=password]').fill(os.environ.pop('OWNER_TEST_PASSWORD'));p.get_by_role('button',name='Войти',exact=True).click();p.wait_for_url('**/admin/')
 assert p.goto(base+'/admin/staff/').status==200;assert p.get_by_role('link',name='historical-synthetic',exact=True).count()==1
 b.close()
