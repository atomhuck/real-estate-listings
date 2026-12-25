"""Local-only route/restore rehearsal against the synthetic acceptance database."""
from pathlib import Path
import sys,os,subprocess,json,time,re,shutil
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'e2e'))
from lab import root,PROJECT,PROFILE,scalar,compose_cmd,REPORT_DIR,FINAL_QUALIFICATION
def main(phase):
 assert phase in ('before','after') and PROJECT.startswith('krasnodar-accept-') and scalar("select count(*) from import_batch")=='0'
 env=os.environ.copy();cmd=compose_cmd(PROJECT)
 rep=REPORT_DIR/'synthetic-recovery'/PROJECT;rep.mkdir(parents=True,exist_ok=True)
 def exe(args,data=None):
  if FINAL_QUALIFICATION and args[0] not in ("stop",) and shutil.disk_usage(root).free<1.5*1024**3:raise RuntimeError("STOP: host disk below 1.5 GiB during recovery")
  p=subprocess.run(cmd+args,input=data,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,env=env,cwd=root);assert p.returncode==0,(args[:2],phase);return p.stdout
 svc='restore-'+phase
 exe(['--profile','restore','up','-d','--wait',svc])
 def q(s,sql):
  return exe(['--profile','restore','exec','-T',s,'psql','-XAtq','-v','ON_ERROR_STOP=1','-U','postgres','-d','estate'],sql.encode()).decode('utf8').strip()
 assert q(svc,'select count(*) from pg_tables where schemaname=\'public\'')=='0','fresh restore volume required'
 locale_equal=None
 if FINAL_QUALIFICATION and os.environ.get('ESTATE_CANDIDATE_INITDB_ARGS'):
  locale_sql="select datlocprovider::text||'|'||coalesce(to_jsonb(d)->>'datlocale',to_jsonb(d)->>'daticulocale') from pg_database d where datname='estate'"
  assert q('db',locale_sql)==q(svc,locale_sql)=='i|en-US';locale_equal=True
 if phase=='after':exe(['stop','edge','web'])
 # This is a throwaway test-owner database, guarded above. Shell and stdout never receive rows.
 file=rep/(phase+'.dump')
 if FINAL_QUALIFICATION and shutil.disk_usage(root).free<1.5*1024**3:raise RuntimeError("STOP: host disk below 1.5 GiB; no new archive")
 with file.open('xb') as f:
  p=subprocess.run(cmd+['exec','-T','db','pg_dump','-U','postgres','-d','estate','-Fc'],stdout=f,stderr=subprocess.DEVNULL,env=env,cwd=root);assert p.returncode==0
 with file.open('rb') as f:
  p=subprocess.run(cmd+['--profile','restore','exec','-T',svc,'pg_restore','-U','postgres','-d','estate','--exit-on-error'],stdin=f,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,env=env,cwd=root);assert p.returncode==0
 tables=q('db',"select tablename from pg_tables where schemaname='public' order by tablename").splitlines()
 for table in tables:
  assert re.fullmatch('[a-z_]+',table)
  s="select encode(sha256(convert_to(coalesce(jsonb_agg(to_jsonb(t) order by to_jsonb(t)::text)::text,'[]'),'UTF8')),'hex') from "+table+" t"
  assert q('db',s)==q(svc,s),table
 leads=int(q(svc,'select count(*) from lead'));assert leads==0 if phase=='before' else leads>=200
 counts={'phase':phase,'independent_target':True,'tables_equal':len(tables),'accepted_leads_recovered':leads,'outbox_rows':int(q(svc,'select count(*) from notification_outbox')),'source_mysql_written':False}
 if locale_equal:counts.update(locale_provider_icu_equal=True,locale='en-US')
 if phase=='after':
  assert counts['outbox_rows']==leads
  # Enable read-only recovery only after a human verifies the archive. No replay to the old site.
 (rep/(phase+'.json')).write_text(json.dumps(counts,indent=2));print(json.dumps(counts))
if __name__=='__main__':main(sys.argv[1])
