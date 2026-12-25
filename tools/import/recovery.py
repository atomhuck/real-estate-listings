from pathlib import Path
import tempfile,time,sys,subprocess,shutil,hashlib,json,re,gzip,os
from rehearse import env_and_cmd,require,ROOT,digest
def main(label):
 d,env,cmd=env_and_cmd(label); require((d/'source-loaded').is_file(),'source not loaded')
 def call(args,data=None,out=False):
  r=subprocess.run(cmd+args,input=data,stdout=subprocess.PIPE if out else subprocess.DEVNULL,stderr=subprocess.DEVNULL,env=env,cwd=ROOT)
  require(not r.returncode,'isolated recovery operation failed: '+args[0]);return r.stdout
 def q(service,sql):
  return call(['exec','-T',service,'psql','-X','-v','ON_ERROR_STOP=1','-U','postgres','-d','estate','-A','-t','-q'],data=sql.encode(),out=True).decode('utf8').strip()
 # Never overwrite previously saved recovery artifacts.
 out=Path(tempfile.mkdtemp(prefix='recovery-proof-',dir=d))
 call(['--profile','restore','up','-d','--wait','recovery'])
 for attempt in range(40):
  try:
   if q('recovery','SELECT 1')=='1':break
  except RuntimeError:pass
  time.sleep(1)
 else:raise RuntimeError('restored database readiness timeout')
 require(q('recovery',"select count(*) from pg_tables where schemaname='public'")=='0','recovery volume already contains objects')
 with (out/'estate.dump').open('xb') as f:
  r=subprocess.run(cmd+['exec','-T','db','pg_dump','--no-password','-U','postgres','-Fc','estate'],stdout=f,stderr=subprocess.DEVNULL,env=env,cwd=ROOT);require(not r.returncode,'backup failed')
 with (out/'estate.dump').open('rb') as f:
  r=subprocess.run(cmd+['exec','-T','recovery','pg_restore','--exit-on-error','-U','postgres','-d','estate'],stdin=f,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,env=env,cwd=ROOT);require(not r.returncode,'restore failed')
 tables=q('db',"select tablename from pg_tables where schemaname='public' order by tablename").splitlines();counts={}
 for t in tables:
  require(re.fullmatch(r'[a-z_]+',t),'unexpected table')
  sql="select count(*)::text||':'||encode(sha256(convert_to(coalesce(jsonb_agg(to_jsonb(x) order by to_jsonb(x)::text)::text,'[]'),'UTF8')),'hex') from "+t+" x"
  src=q('db',sql);dest=q('recovery',sql);require(src==dest,'restored rows differ');counts[t]=int(src.split(':')[0])
 seqsql="select sequencename||':'||coalesce(last_value::text,'NULL') from pg_sequences where schemaname='public' order by sequencename";require(q('db',seqsql)==q('recovery',seqsql),'restored sequences differ')
 files=0;missing=unreferenced=0;references=0;dups=0
 if (d/'media').is_dir():
  shutil.copytree(d/'media',out/'media')
  srcs={p.relative_to(d/'media').as_posix() for p in (d/'media').rglob('*') if p.is_file()}
  refs=json.loads(q('db',"select coalesce(json_agg(p)::text,'[]') from (select img as p from building union all select images from building_image) r"))
  valid={p for p in refs if p};references=len(refs);missing=len(valid-srcs);unreferenced=len(srcs-valid);dups=len(refs)-len(valid)
  for n in srcs:
   with (d/'media'/n).open('rb') as a,(out/'media'/n).open('rb') as b:require(digest(a)==digest(b),'restored media differs')
   files+=1
 report={'label':label,'postgres_tables_verified':len(tables),'postgres_rows_verified':sum(counts.values()),'sequences_equal':True,'media_files_verified':files,'media_references':references,'missing_media_paths':missing,'extra_media_files':unreferenced,'nonunique_or_empty_refs':dups,'outbox_after_restore':counts['notification_outbox']}
 (ROOT/'reports'/('recovery-'+label+'.json')).write_text(json.dumps(report,indent=2));print(json.dumps(report))
if __name__=='__main__':
 try:main(sys.argv[1])
 except RuntimeError as e:print('FAILED:',e);sys.exit(1)
 except Exception as e:print('FAILED:',type(e).__name__);sys.exit(1)
