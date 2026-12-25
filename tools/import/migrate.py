"""Offline one-shot ETL. No destination host, port or DSN may be supplied."""
from pathlib import Path
import sys,os,datetime,json,hashlib
import pymysql,psycopg
from psycopg.types.json import Jsonb
from psycopg.rows import dict_row
def secret(n):return Path('/run/secrets',n).read_text().strip()
class GateError(ValueError):pass
def require(ok,code):
 if not ok:raise GateError(code)
domain={
 'newbuildings_building':('building','id name_text price pub_date address_text layout_text builder img'),
 'newbuildings_descriptionbuild':('building_description','id building_id area_text floors type_of_house_text description parking_status_text'),
 'newbuildings_layout':('layout','id building_id rooms total_area price'),
 'newbuildings_buildingimage':('building_image','id building_id images'),
 'newbuildings_person':('lead','id name lastname middle_name phone_number from_email time_of_calling comment_text')}
archive={'auth_group':'id name','auth_permission':'id name content_type_id codename','auth_user':'id password last_login is_superuser username first_name last_name email is_staff is_active date_joined','auth_group_permissions':'id group_id permission_id','auth_user_groups':'id user_id group_id','auth_user_user_permissions':'id user_id permission_id','django_content_type':'id app_label model','django_admin_log':'id action_time object_id object_repr action_flag change_message content_type_id user_id'}
schema={**{t:cols for t,(_,cols) in domain.items()},**archive,'django_session':'session_key session_data expire_date','django_migrations':'id app name applied'}
def normalize(v):
 if isinstance(v,datetime.datetime):
  if v.tzinfo is None:v=v.replace(tzinfo=datetime.timezone.utc)
  return v.astimezone(datetime.timezone.utc).isoformat(timespec='microseconds')
 return v
def main():
 require(not any(os.environ.get(k) for k in ('DATABASE_URL','MYSQL_HOST','PGHOST','PGSERVICE','HTTP_PROXY','HTTPS_PROXY','ALL_PROXY')),'unsafe environment override')
 src=pymysql.connect(host='srcmysql',port=3306,user='estate_reader',password=secret('reader'),db='estate_fixture',charset='utf8mb4',cursorclass=pymysql.cursors.DictCursor,read_timeout=60)
 target=psycopg.connect(host='db',port=5432,dbname='estate',user='estate_migrator',password=secret('migrator'),row_factory=dict_row)
 snap=secret('snapshot');require(len(snap)==64,'invalid snapshot identity')
 counts={};matches={};history={}
 with src.cursor() as a,target as conn,conn.cursor() as b:
  a.execute("SET SESSION TRANSACTION READ ONLY");a.execute("SET SESSION time_zone='+00:00'");a.execute("START TRANSACTION WITH CONSISTENT SNAPSHOT")
  a.execute("SELECT TABLE_NAME,COLUMN_NAME FROM information_schema.COLUMNS WHERE TABLE_SCHEMA='estate_fixture'"); found={}
  for r in a:found.setdefault(r['TABLE_NAME'],set()).add(r['COLUMN_NAME'])
  a.execute("select table_name,column_name,column_type,is_nullable,coalesce(datetime_precision,-1) as dt from information_schema.columns where table_schema='estate_fixture' order by table_name,ordinal_position")
  obs=[[str(x) for x in r.values()] for r in a.fetchall()]
  require(obs==json.loads(Path('/job/expected_schema.json').read_text()),'column type, size, order, precision or nullability drift')
  require(set(found)==set(schema),'unknown tables')
  for t,cols in schema.items():require(found[t]==set(cols.split()),'schema drift in '+t)
  b.execute("select pg_advisory_xact_lock(969518122)");b.execute("set local time zone 'UTC'")
  b.execute("select snapshot_id from import_batch");batches=b.fetchall();require(not batches or len(batches)==1 and batches[0]['snapshot_id']==snap,'alien or changed snapshot');again=bool(batches)
  for source,(dest,columns) in domain.items():
   cols=columns.split();c=','.join(cols)
   a.execute('select '+c+' from '+source+' order by id'); selected=a.fetchall();counts[source]=len(selected)
   if not again:
    b.execute('select count(*) as n from '+dest);require(b.fetchone()['n']==0,'target is not empty')
    inscols=cols+(['source'] if dest=='lead' else []);q='insert into '+dest+'('+','.join(inscols)+') values('+','.join(['%s']*len(inscols))+')'
    args=[tuple((v.replace(tzinfo=datetime.timezone.utc) if isinstance(v,datetime.datetime) and v.tzinfo is None else v) for v in [r[k] for k in cols])+ (('LEGACY_UNKNOWN',) if dest=='lead' else ()) for r in selected]
    stage='stage_'+dest
    b.execute('create temporary table '+stage+' on commit drop as select '+','.join(inscols)+' from '+dest+' with no data')
    if args:b.executemany(q.replace('insert into '+dest+'(', 'insert into '+stage+'('),args)
    b.execute('insert into '+dest+'('+','.join(inscols)+') select '+','.join(inscols)+' from '+stage)
    b.execute('select count(*) as n from '+stage);require(b.fetchone()['n']==len(selected),'staging checkpoint mismatch')
   b.execute('select '+c+' from '+dest+' order by id');other=b.fetchall();require(len(selected)==len(other),'row count mismatch '+dest);matched=sum(all(normalize(x[k])==normalize(y[k]) for k in cols) for x,y in zip(selected,other));require(matched==len(other),'field mismatch '+dest);matches[dest]=matched
   if not again:b.execute("select setval(pg_get_serial_sequence(%s,'id'),coalesce(max(id),1),max(id) is not null) from "+dest,(dest,))
  for t,names in archive.items():
   cols=[n for n in names.split() if n!='password'];a.execute('select '+','.join(cols)+' from '+t+' order by id');rows=a.fetchall();docs={r['id']:{k:normalize(v) for k,v in r.items()} for r in rows};history[t]=len(rows)
   if not again and docs:b.executemany("insert into legacy_access_archive(table_name,source_id,record) values(%s,%s,%s)",[(t,i,Jsonb(d)) for i,d in docs.items()])
   b.execute("select source_id,record from legacy_access_archive where table_name=%s",(t,));require(docs=={r['source_id']:r['record'] for r in b.fetchall()},'archive mismatch '+t)
  # Persist names as disabled accounts only. No source password hash or active session is read.
  a.execute("select id,username,is_superuser from auth_user order by id");users=a.fetchall()
  if not again:
   for u in users:
    b.execute("insert into staff(id,username,pass_hash,enabled) values(%s,%s,NULL,false)",(u['id'],u['username']))
    if u['is_superuser']:b.execute("insert into staff_role(staff_id,role) values(%s,'OWNER')",(u['id'],))
   b.execute("select setval(pg_get_serial_sequence('staff','id'),coalesce(max(id),1),max(id) is not null) from staff")
  b.execute("select id,username,enabled,pass_hash is null as no_credential from staff order by id")
  loaded=b.fetchall();require(len(loaded)==len(users),'disabled staff mismatch')
  require(all(x['id']==y['id'] and x['username']==y['username'] and not y['enabled'] and y['no_credential'] for x,y in zip(users,loaded)),'unsafe or mismatched staff activation')
  for t in ('django_session','django_migrations'):a.execute('select count(*) as n from '+t);history[t]=a.fetchone()['n']
  b.execute("select count(*) as n from notification_outbox");require(b.fetchone()['n']==0,'unexpected notifications')
  b.execute("select count(*) as n from lead where source<>'LEGACY_UNKNOWN' or accepted_at is not null or consent_at is not null or building_id is not null");require(b.fetchone()['n']==0,'invented history')
  if not again:b.execute("insert into import_batch(snapshot_id) values(%s)",(snap,))
 src.close()
 print(json.dumps({'repeat':again,'domain_rows':counts,'field_verified':matches,'old_service_rows':history,'outbox':0,'active_sessions_imported':0,'credentials_imported':0},sort_keys=True))
if __name__=='__main__':
 try:main()
 except Exception as e:
  print(json.dumps({'status':'FAILED','type':type(e).__name__,'code':str(e) if type(e)==GateError and len(str(e))<80 else getattr(e,'sqlstate',None)}));sys.exit(1)
