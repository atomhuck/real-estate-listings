import unittest,os,socket
from unittest.mock import patch
import django
from django.conf import settings
assert os.environ.get('DJANGO_SETTINGS_MODULE')=='settings_lab'
assert settings.DATABASES['default']['NAME']==':memory:' and settings.EMAIL_BACKEND.endswith('locmem.EmailBackend')
def denied(*a,**k): raise AssertionError('Network disallowed')
socket.socket.connect=denied
django.setup()
from django.core.management import call_command
from django.test import Client
from django.utils import timezone
from newbuildings.models import Building,Person
class Baseline(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  call_command('migrate',verbosity=0)
  Building.objects.bulk_create([Building(name_text=f'Тестовый ЖК {i}',price=(i//2)*1000,pub_date=timezone.now(),address_text='45, 39',layout_text='Студия',builder='Тест',img='images/test.png') for i in range(25)])
 def test_routes(self):
  c=Client()
  for path,status in [('/',200),('/1/',200),('/4040/',404),('/form/',200),('/robots.txt',200),('/sitemap.xml',200),('/admin/',302),('/api-auth/login/',200)]:
   with self.subTest(path=path):self.assertEqual(c.get(path).status_code,status)
 def test_page(self):
  from django.test.utils import setup_test_environment
  setup_test_environment()
  c=Client()
  for query,n,page in [('',12,1),('?page=2',12,2),('?page=0',1,3),('?page=bad',12,1),('?price__gt=1+000&price__lt=3000',2,1),('?name_text=unknown',0,1)]:
   with self.subTest(q=query):
    p=c.get('/'+query).context['page_obj'];self.assertEqual(len(p),n);self.assertEqual(p.number,page)
 def test_invalid_lead(self):
  c=Client()
  for url in ['/form/','/1/']:self.assertEqual(c.post(url,{}).status_code,200)
  self.assertEqual(Person.objects.count(),0)
