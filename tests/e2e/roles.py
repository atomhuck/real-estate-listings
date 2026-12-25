from lab import *
from PIL import Image
from io import BytesIO
def login(username,pw):
 s=session();r=get(s,'/login');r=post(s,'/login',{'_csrf':csrf(r),'username':username,'password':pw});assert r.status_code==302 and 'error' not in r.headers.get('Location','');return s
def act(s,view,path,f,files=None):
 r=get(s,view);assert r.status_code==200,(view,r.status_code)
 return post(s,path,dict(f,_csrf=csrf(r)),files)
def main():
 assert scalar("select count(*) from import_batch")=='0'
 owner=login('local-owner',(root/'.local-secrets/bootstrap').read_text());pw=uuid.uuid4().hex;tag=uuid.uuid4().hex[:8];sessions={}
 for role in ['EDITOR','MANAGER']:
  user=role.lower()+tag;f={'username':user,'password':pw,'enabled':'on','role':role};assert act(owner,'/admin/staff/','/admin/staff/account',f).status_code==302;sessions[role]=login(user,pw)
 matrix=0
 for role,s in sessions.items():
  for path,allow in [('/admin/',True),('/admin/catalog/',role=='EDITOR'),('/admin/leads/',role=='MANAGER'),('/admin/staff/',False)]:
   assert get(s,path).status_code==(200 if allow else 403),(role,path);matrix+=1
 ed=sessions['EDITOR'];f={'name_text':'Репетиция '+tag,'price':'5000','address_text':'Учебный адрес','layout_text':'Студия','builder':'Учебный застройщик'}
 png=BytesIO();Image.new('RGB',(16,16),(50,120,190)).save(png,format='PNG');pic=png.getvalue()
 r=act(ed,'/admin/catalog/0/','/admin/catalog/0/',f,files={'photo':('pic.png',pic,'image/png')});assert r.status_code==302
 ident=int(r.headers['Location'].rstrip('/').split('/')[-1]);view=f'/admin/catalog/{ident}/'; child=view+'children'
 rollback=dict(f,name_text='Нельзя сохранить',line_count='1',k0_kind='layout',k0_child='0',k0_rooms='bad',k0_price='1',k0_total_area='24');assert act(ed,view,view,rollback).status_code==400;assert scalar('select name_text from building where id='+str(ident))==f['name_text']
 for n in range(8):
  r=act(ed,view,child,{'kind':'layout','child':'0','rooms':str(n),'total_area':'25','price':'договорная'});assert r.status_code==302
 assert act(ed,view,child,{'kind':'layout','child':'0','rooms':'1','total_area':'20','price':'0'}).status_code==400
 for kind,fields,limit in [('building_description',{'area_text':'25','floors':'4','type_of_house_text':'Кирпич','description':'Тест','parking_status_text':'Есть'},1),('building_image',{},10)]:
  for i in range(limit+1):
   r=act(ed,view,child,{'kind':kind,'child':'0',**fields},files={'photo':('pic.png',pic,'image/png')} if kind=='building_image' else None);assert r.status_code==(302 if i<limit else 400),(kind,i,r.status_code)
 r=get(ed,f'/{ident}/');soup=BeautifulSoup(r.content,'html.parser');active=soup.select_one('#carouselExampleIndicators .carousel-item.active img');assert r.status_code==200 and active and active.get('src');img=get(ed,active['src']);assert img.status_code==200 and img.headers['Content-Type'].startswith('image/png')
 # Remove own test entity only, then exercise session invalidation by owner.
 assert act(ed,view,view+'delete',{}).status_code==302;assert get(ed,f'/{ident}/').status_code==404
 assert act(owner,'/admin/staff/','/admin/staff/account',{'username':'editor'+tag,'role':'EDITOR'}).status_code==302
 assert get(ed,'/admin/catalog/').status_code in (302,403)
 # A group can grant a disabled-by-default account editor access; removal invalidates current sessions.
 group='g'+tag;assert act(owner,'/admin/staff/','/admin/staff/group',{'name':group,'role':'EDITOR'}).status_code==302;gid=scalar("select id from staff_group where name='"+group+"'");group_user='guser'+tag;assert act(owner,'/admin/staff/','/admin/staff/account',{'username':group_user,'password':pw,'enabled':'on','group_id':gid}).status_code==302;gs=login(group_user,pw);assert get(gs,'/admin/catalog/').status_code==200;assert act(owner,'/admin/staff/','/admin/staff/group/'+gid+'/delete',{'confirm':'yes'}).status_code==302;assert get(gs,'/admin/catalog/').status_code in (302,403)
 report={'bulk_child_failure_rolls_back_parent':True,'group_grant_revoke':True,'role_route_checks':matrix,'disabled_session_rejected':True,'limits_verified':[1,8,10],'synthetic_image_roundtrip':True,'create_delete':True};print(json.dumps(report));(REPORT_DIR/('roles-'+PROFILE+'.json')).write_text(json.dumps(report,indent=2))
if __name__=='__main__':main()
