from pathlib import Path
import json,sys,subprocess
from rehearse import env_and_cmd,ROOT,require
def main(label):
 assert label.startswith('synthetic-') and (ROOT/'reports'/('etl-'+label+'.json')).is_file()
 d,env,cmd=env_and_cmd(label)
 def proc(args,data=None):return subprocess.run(cmd+args,input=data,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,env=env,cwd=ROOT)
 def sql(q):
  r=proc(['exec','-T','db','psql','-XAtq','-v','ON_ERROR_STOP=1','-U','postgres','-d','estate'],q.encode());assert not r.returncode;return r.stdout.decode().strip()
 def rejected(args):
  r=proc(['run','--rm','--no-deps',*args,'loader']);assert r.returncode!=0
  j=json.loads(r.stdout.splitlines()[-1]);assert j['status']=='FAILED';return j['code']
 assert sql("select count(*) from building where name_text='Синтетика' and id=1 and price=0")=='1' and sql('select count(*) from building')=='1'
 assert rejected(['-e','PGHOST=not-an-approved-target.invalid'])=='unsafe environment override'
 bad=ROOT/'tests/fixtures/schema-negative.json'
 schema=json.loads((ROOT/'tools/import/expected_schema.json').read_text());schema[0][2]='incompatible';bad.write_text(json.dumps(schema),encoding='utf8')
 assert 'drift' in rejected(['-v',str(bad)+':/job/expected_schema.json:ro'])
 try:
  sql("update building set price=1 where id=1 and name_text='Синтетика'")
  assert 'field mismatch' in rejected([]);assert sql('select price from building where id=1')=='1'
 finally:sql("update building set price=0 where id=1 and name_text='Синтетика'")
 require(sql('select count(*) from notification_outbox')=='0','unexpected outbox')
 result={'unapproved_target_rejected':True,'schema_drift_rejected':True,'changed_target_refused_not_overwritten':True,'outbox':0}
 (ROOT/'reports/final-etl-negative.json').write_text(json.dumps(result));print(json.dumps(result))
if __name__=='__main__':main(sys.argv[1])
