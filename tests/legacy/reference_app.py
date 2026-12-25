"""Local-only reference, never imports production settings. Database address isn't configurable."""
import os,socket,pathlib
assert os.environ.get('DJANGO_SETTINGS_MODULE')=='settings_lab' and os.environ.get('REFERENCE_MYSQL')=='synthetic-only'
import pymysql
pymysql.install_as_MySQLdb()
allowed={res[4][0] for res in socket.getaddrinfo('reference-db',3306)}
from ipaddress import ip_address
assert allowed and all(ip_address(i).is_private for i in allowed)
orig=socket.socket.connect
def guarded(self,target):
 if not isinstance(target,tuple) or target[1]!=3306 or target[0] not in allowed:raise RuntimeError('Reference outbound blocked')
 return orig(self,target)
socket.socket.connect=guarded
import django
django.setup()
from django.conf import settings
assert settings.DATABASES['default']['HOST']=='reference-db' and settings.EMAIL_BACKEND.endswith('locmem.EmailBackend')
from django.core.management import call_command
from django.utils import timezone
from newbuildings.models import Building,Layout,DescriptionBuild
call_command('migrate',verbosity=0)
if Building.objects.count()==0:
 Building.objects.bulk_create([Building(name_text=f'Тестовый ЖК {i+1}',price=(i//2)*1000,pub_date=timezone.now(),address_text='45, 39',layout_text='Студия',builder='Тест',img='images/fixture.png') for i in range(25)])
 Layout.objects.create(building_id=1,rooms=0,total_area=23,price='от 1500000')
 DescriptionBuild.objects.create(building_id=1,area_text='125',floors=8,type_of_house_text='Кирпич',description='Учебное описание',parking_status_text='Есть')
from django.core.wsgi import get_wsgi_application
from django.contrib.staticfiles.handlers import StaticFilesHandler
handler=StaticFilesHandler(get_wsgi_application())
def app(env,start):
 if env.get('PATH_INFO')=='/media/images/fixture.png':
  data=pathlib.Path('fixture.png').read_bytes();start('200 OK',[('Content-Type','image/png'),('Content-Length',str(len(data)))]);return [data]
 return handler(env,start)
