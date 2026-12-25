"""Additional public, strictly synthetic visual fixture. Separate database from the benchmark."""
from pathlib import Path
from reference_app import app as base
from newbuildings.models import Building,Layout,DescriptionBuild,BuildingImage
from django.utils import timezone
b,_=Building.objects.get_or_create(id=1001,defaults=dict(name_text='Демо-квартал «Южный сад»',price=5400000,pub_date=timezone.now(),address_text='45.02, 39.01',layout_text='Студии и семейные квартиры',builder='Демо-застройщик',img='images/demo-front.png'))
for i,name in enumerate(('demo-front.png','demo-court.png','demo-evening.png')):
 BuildingImage.objects.get_or_create(id=5001+i,defaults=dict(building_id=b.id,images='images/'+name))
for i,(rooms,area,price) in enumerate([(0,23,'от 3,4 млн'),(1,38,'4 900 000'),(2,61,'7 100 000')]):
 Layout.objects.get_or_create(id=5001+i,defaults=dict(building_id=b.id,rooms=rooms,total_area=area,price=price))
DescriptionBuild.objects.get_or_create(id=5001,defaults=dict(building_id=b.id,area_text='61 м²',floors=11,type_of_house_text='Монолитный',description='Синтетическое описание квартала для проверки интерфейса.',parking_status_text='Наземная'))
def app(env,start):
 path=env.get('PATH_INFO','')
 for n in ('demo-front.png','demo-court.png','demo-evening.png'):
  if path=='/media/images/'+n:
   d=(Path('/ui-media')/n).read_bytes();start('200 OK',[('Content-Type','image/png'),('Content-Length',str(len(d)))]);return [d]
 return base(env,start)
