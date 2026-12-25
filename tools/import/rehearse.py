"""Run one fresh, isolated rehearsal. Outputs aggregate JSON only; private rows never go into the terminal."""
import argparse,pathlib,tempfile,os,subprocess,secrets,re,gzip,tarfile,hashlib,sys,json,shutil,io,time,posixpath,collections
ROOT=pathlib.Path(__file__).resolve().parents[2]; CFG=ROOT/'compose.private.yaml'
BACK=pathlib.Path(os.environ['LOCAL_SNAPSHOT_DIR']).resolve() if os.environ.get('LOCAL_SNAPSHOT_DIR') else None
def require(ok,msg):
 if not ok:raise RuntimeError(msg)
def digest(f):
 h=hashlib.sha256()
 for b in iter(lambda:f.read(1024*1024),b''):h.update(b)
 return h.hexdigest()
def checked_snapshot():
 require(BACK is not None and BACK.is_dir(), "Define LOCAL_SNAPSHOT_DIR outside the repository")
 require(not BACK.is_relative_to(ROOT.resolve()), "Snapshots must not be stored in the repository")
 manifest=(BACK/'SHA256.txt').read_text('utf-8-sig').splitlines();result=[]
 for n in ('database.sql.gz','newsite.tar.gz'):
  with (BACK/n).open('rb') as f:h=digest(f)
  require(any(n in line and h in line.lower() for line in manifest),'checksum mismatch');result.append(h)
 return hashlib.sha256(''.join(result).encode()).hexdigest()
def env_and_cmd(label):
 require(re.fullmatch(r'(?:synthetic|private)-[a-z0-9]{1,14}',label),'invalid run label')
 d=pathlib.Path(os.environ['LOCALAPPDATA'])/'KrasnodarMigration'/'private'/label
 cmd=['docker','compose','-p','krasnodar-rehearsal-'+label,'-f',str(CFG)];track=os.environ.get('ESTATE_ETL_TRACK','v5');require(track in ('v5','v7','alpine-candidate'),'unknown local ETL track')
 if track=='v7':cmd+=['-f',str(ROOT/'compose.private-v7.yaml')]
 if track=='alpine-candidate':
  require(re.fullmatch(r'(?:synthetic|private)-alpg[12]',label),'Alpine candidate requires unique new label')
  require((d/'compose.network.yaml').is_file(),'explicit isolated new network override required')
  for tag,expected in {'krasnodar-security-candidate:postgres-17.11-alpine324-20261225':'sha256:0dcc9e43c1297c6a47915bf8f02a17485d7bd5915880d806f366f1c46784212e','krasnodar-estate-app:final-os-patch-candidate':'sha256:c40152b20ed019ccf6a34c04266d9de50e3b9c55fb5d8a989705bcb849a705ca','krasnodar-etl-local:1':'sha256:4c689534b1f867b51ea2f988d93075bd41b3b8ed9aa3d2cf42cd2ef058672ae5'}.items():
   actual=subprocess.check_output(['docker','image','inspect',tag,'--format','{{.Id}}'],text=True).strip();require(actual==expected,'unexpected Alpine rehearsal image digest')
  cmd+=['-f',str(ROOT/'compose.private-alpine-candidate.yaml'),'-f',str(d/'compose.network.yaml')]
 return d,{**os.environ,'PRIVATE_SECRETS':(d/'secrets').as_posix()},cmd
def drive(label,mode):
 d,env,cmd=env_and_cmd(label); require(label.startswith(mode+'-'),'mode mismatch')
 def call(args,data=None,output=False):
  r=subprocess.run(cmd+args,input=data,stdout=subprocess.PIPE if output else subprocess.DEVNULL,stderr=subprocess.PIPE,env=env,cwd=ROOT)
  if r.returncode:
   error=re.search(rb'ERROR (\d+) \(([A-Z0-9]+)\)(?: at line (\d+))?',r.stderr or b'')
   detail=(' db-code '+error.group(0).decode('ascii')) if error else ''
   if args[0]=='run' and r.stdout:
    try: detail+=' loader '+json.loads(r.stdout.splitlines()[-1]).get('code','')
    except Exception:pass
   raise RuntimeError('isolated operation failed: '+args[0]+' '+args[-1][:26]+detail)
  return r.stdout
 def sql(command,data=None,output=False):
  return call(['exec','-T','srcmysql','sh','-c','export MYSQL_PWD="$(cat /run/secrets/mysqlroot)"; exec mysql --protocol=socket -u root --default-character-set=utf8mb4 --binary-mode=1 -N estate_fixture '+command],data,output)
 require(shutil.disk_usage(ROOT).free>3*1024**3,'insufficient local disk')
 phase='private' if mode=='private' else 'synthetic'; snap=checked_snapshot() if mode=='private' else hashlib.sha256(b'krasnodar-synthetic-v1').hexdigest()
 if mode=='private':require((ROOT/'reports/etl-synthetic-pass.json').is_file(),'first pass synthetic ETL')
 d.mkdir(parents=True,exist_ok=True); sec=d/'secrets';sec.mkdir(exist_ok=True)
 for n in ('root','migrator','app','reader','mysqlroot','snapshot'):
  p=sec/n
  if not p.exists():p.write_text(snap if n=='snapshot' else secrets.token_hex(32),encoding='ascii')
 require((sec/'snapshot').read_text()==snap,'existing run uses a different snapshot')
 call(['config','--quiet']);
 if env.get('ESTATE_ETL_TRACK')=='alpine-candidate':call(['up','-d','--no-build','--pull','never','--wait','db','srcmysql'])
 else:call(['build','loader']);call(['up','-d','--wait','db','srcmysql'])
 for svc in ('db','srcmysql'):
  cid=call(['ps','-q',svc],output=True).decode().strip()
  info=json.loads(subprocess.check_output(['docker','inspect',cid]))[0]
  require(info['Config']['Labels']['com.docker.compose.project']=='krasnodar-rehearsal-'+label,'not own container')
  require(not info['HostConfig'].get('PortBindings'),'source or target exposed')
  for net in info['NetworkSettings']['Networks']:
   require(json.loads(subprocess.check_output(['docker','network','inspect',net]))[0]['Internal'],'network is not internal')
 for attempt in range(50):
  try:
   if sql('',b"select count(*) from mysql.user where user='estate_reader';",True).strip()==b'1':break
  except RuntimeError:pass
  time.sleep(2)
 else:raise RuntimeError('source reader not ready')
 call(['run','--rm','--no-deps','migrate'])
 if not (d/'source-loaded').exists():
  require(sql('',b"SELECT COUNT(*) FROM information_schema.tables WHERE table_schema='estate_fixture';",True).strip()==b'0','MySQL copy is non-empty: select a fresh rehearsal')
  if mode=='private':
   # Neither dump text nor server errors containing values are logged.
   with gzip.open(BACK/'database.sql.gz','rb') as f: stream=f.read()
  else:
   # DDL only. Discard all original INSERTs and account/session values.
   with gzip.open(BACK/'database.sql.gz','rt',encoding='utf8') as f: source=f.read()
   ddl=re.findall(r'^CREATE TABLE \x60[a-z0-9_]+\x60 \(\n.*?^\) ENGINE=.*?;\s*$',source,re.M|re.S)
   require(len(ddl)==15,'synthetic schema extraction failed')
   stream=("SET FOREIGN_KEY_CHECKS=0;\n"+'\n'.join(ddl)+"\nSET FOREIGN_KEY_CHECKS=1;\nINSERT INTO newbuildings_building (id,name_text,pub_date,address_text,layout_text,builder,img,price) VALUES(1,'Синтетика','2026-03-01 10:00:00','Лаборатория','Студия','Тест','images/fixture.png',0);\nINSERT INTO newbuildings_layout(id,rooms,total_area,price,building_id) VALUES(1,0,23,'цена 0',1);\nINSERT INTO newbuildings_person(id,name,lastname,middle_name,phone_number,time_of_calling,comment_text,from_email) VALUES(1,'Тест','Пример','Отчество','',NULL,'','test@example.invalid');").encode()
  if label=='synthetic-badfk' and mode=='synthetic':stream=stream.replace(b'INSERT INTO newbuildings_layout(id,rooms,total_area,price,building_id) VALUES(1,0,23,',b'SET FOREIGN_KEY_CHECKS=0; INSERT INTO newbuildings_layout(id,rooms,total_area,price,building_id) VALUES(1,0,23,').replace("цена 0',1);".encode(),"цена 0',99999); SET FOREIGN_KEY_CHECKS=1;".encode())
  sql('',stream);del stream
  sql('',b"SET GLOBAL super_read_only=ON;");(d/'source-loaded').touch()
 sql('',b"SET GLOBAL super_read_only=ON;")
 report={'label':label,'track':env.get('ESTATE_ETL_TRACK','v5'),'all_networks_internal':True,'published_db_ports':0,'mysql_read_only':sql('',b'SELECT @@global.super_read_only;',True).strip()==b'1','runs':[]}
 if label=='synthetic-badfk' and mode=='synthetic':
  check=subprocess.run(cmd+['run','--rm','--no-deps','loader'],stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,env=env,cwd=ROOT);require(check.returncode!=0 and json.loads(check.stdout.splitlines()[-1]).get('code')=='23503','expected FK failure absent')
  empty=call(['exec','-T','db','psql','-U','postgres','-d','estate','-Atc','select (select count(*) from building)+(select count(*) from lead)+(select count(*) from import_batch)+(select count(*) from notification_outbox)'],output=True).strip();require(empty==b'0','partial import survived rollback');(ROOT/'reports/etl-fk-negative.json').write_text(json.dumps({'foreign_key_refused':True,'partial_rows_after_rollback':0}));print('Synthetic FK failure fully rolled back');return
 for k in range(2):
  result=call(['run','--rm','--no-deps','loader'],output=True);report['runs'].append(json.loads(result.decode().strip().splitlines()[-1]))
 require(report['runs'][1]['repeat'] and all(r['outbox']==0 for r in report['runs']),'unexpected repeat import')
 if mode=='private':report['media']=media(d)
 (ROOT/'reports'/('etl-'+label+'.json')).write_text(json.dumps(report,indent=2),encoding='utf8')
 if mode=='synthetic':(ROOT/'reports/etl-synthetic-pass.json').write_text(json.dumps(report),encoding='utf8')
 print(json.dumps(report,ensure_ascii=True))
def media(d):
 target=d/'media';target.mkdir(exist_ok=True);seen={};count=0;total=0
 with tarfile.open(BACK/'newsite.tar.gz','r:gz') as t:
  for m in t:
   n='/'+m.name.lstrip('/')
   if '/media/' not in n or not m.isfile():continue
   rel=n.split('/media/',1)[1]
   parts=pathlib.PurePosixPath(rel).parts
   require(not any(x in ('.','..') or '\\' in x or ':' in x or x.endswith(('.', ' ')) for x in parts) and not rel.startswith('/'),'unsafe media path')
   casekey=rel.casefold();require(casekey not in seen,'media case collision');seen[casekey]=True
   goal=target.joinpath(*parts)
   require(goal.resolve().is_relative_to(target.resolve()),'unsafe media target')
   goal.parent.mkdir(parents=True,exist_ok=True)
   src=t.extractfile(m);h=hashlib.sha256()
   if goal.exists():
    with goal.open('rb') as f:old=digest(f)
    require(old==digest(src),'existing media differs')
   else:
    with goal.open('xb') as f:
     for block in iter(lambda:src.read(1024*1024),b''):h.update(block);f.write(block)
    with goal.open('rb') as f:require(h.hexdigest()==digest(f),'media copy differs')
   count+=1;total+=m.size
 return {'files_verified':count,'bytes_verified':total}
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('mode',choices=['synthetic','private']);p.add_argument('label');a=p.parse_args()
 try:drive(a.label,a.mode)
 except RuntimeError as e:print('FAILED:',str(e));sys.exit(1)
 except Exception as e:print('FAILED:',type(e).__name__);sys.exit(1)
