import django,os,socket
assert os.environ.get('DJANGO_SETTINGS_MODULE')=='settings_lab'
django.setup()
from django.conf import settings
assert settings.DATABASES['default']['NAME']==':memory:' and settings.EMAIL_BACKEND.endswith('locmem.EmailBackend')
from django.core.management import call_command
from django.utils import timezone
from newbuildings.models import Building,Layout,DescriptionBuild
call_command('migrate',verbosity=0)
Building.objects.bulk_create([Building(name_text=f'Тестовый ЖК {i}',price=(i//2)*1000,pub_date=timezone.now(),address_text='45, 39',layout_text='Студия',builder='Тест',img='images/fixture.png') for i in range(25)])
Layout.objects.create(building_id=1,rooms=0,total_area=23,price='от 1500000')
DescriptionBuild.objects.create(building_id=1,area_text='125',floors=8,type_of_house_text='Кирпич',description='Учебное описание',parking_status_text='Есть')
from wsgiref.simple_server import make_server,WSGIRequestHandler
from django.core.wsgi import get_wsgi_application
from django.contrib.staticfiles.handlers import StaticFilesHandler
class Silent(WSGIRequestHandler):
 def log_message(self,*a):pass
app=StaticFilesHandler(get_wsgi_application())
def serve(env,start):
 if env.get('PATH_INFO')=='/media/images/fixture.png':
  data=open('fixture.png','rb').read();start('200 OK',[('Content-Type','image/png'),('Content-Length',str(len(data)))]);return [data]
 return app(env,start)
def reject(*a,**k):raise RuntimeError('No outbound network in reference fixture')
socket.socket.connect=reject
with make_server('0.0.0.0',8080,serve,handler_class=Silent) as server:server.serve_forever()
