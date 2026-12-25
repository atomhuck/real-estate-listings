from roles import *
def main():
 assert PROJECT.startswith('krasnodar-accept-') and scalar("select count(*) from import_batch")=='0'
 from db_fail import write_sql
 s=session();sizes={}
 try:
  for n in [0,1,12,13,25]:
   write_sql("update building set name_text=case when id<="+str(n)+" then 'Пакет '||id else 'Тестовый ЖК '||id end where id between 1 and 25 and builder='Тест'")
   u='/?name_text='+requests.utils.quote('Пакет');v=get(s,u);assert v.status_code==200
   cnt=len(BeautifulSoup(v.content,'html.parser').select('.property-card'));assert cnt==min(12,n)
   cnt2=len(BeautifulSoup(get(s,u+'&page=2').content,'html.parser').select('.property-card'))
   assert cnt2==(min(12,n) if n<=12 else min(12,n-12));sizes[n]=[cnt,cnt2]
 finally:write_sql("update building set name_text='Тестовый ЖК '||id where id between 1 and 25 and builder='Тест'")
 owner=login('local-owner',(root/'.local-secrets/bootstrap').read_text());pw=uuid.uuid4().hex;tag=uuid.uuid4().hex[:8];denied=0
 for role,paths in [('MANAGER',['/admin/catalog/0/','/admin/catalog/1/','/admin/catalog/1/delete','/admin/catalog/1/children','/admin/staff/group','/admin/staff/account','/admin/staff/group/99999/delete','/admin/staff/account/99999/delete']),('EDITOR',['/admin/leads/1/','/admin/leads/1/retry','/admin/staff/group','/admin/staff/account','/admin/staff/group/99999/delete','/admin/staff/account/99999/delete'])]:
  name='perm'+role+tag;assert act(owner,'/admin/staff/','/admin/staff/account',{'username':name,'password':pw,'enabled':'on','role':role}).status_code==302
  who=login(name,pw);fr=form(who,'/form/')
  for path in paths:
   assert post(who,path,{'_csrf':fr['_csrf']}).status_code==403,(role,path);denied+=1
 for path in ['/admin/','/admin/staff/','/admin/catalog/','/admin/leads/']:assert get(s,path).status_code==302
 ready=get(s,'/actuator/health/readiness');assert ready.status_code==200 and ready.headers.get('X-Content-Type-Options')=='nosniff'
 unknown=session().get(BASE+'/',headers={'Host':'not-approved.invalid'},allow_redirects=False,timeout=5);assert unknown.status_code==400
 for path in ['/media/not-a-photo.txt','/media/no-photo.jpg']:assert get(s,path).status_code==404
 rep={'sizes':sizes,'forbidden_authenticated_posts':denied,'guest_sections_redirected':4,'nosniff':True,'unapproved_host':400}
 (REPORT_DIR/('extra-matrix-'+PROFILE+'.json')).write_text(json.dumps(rep,indent=2));print(json.dumps(rep))
if __name__=='__main__':main()
