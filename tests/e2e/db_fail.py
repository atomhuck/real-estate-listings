from lab import *
def write_sql(sql):
 assert PROJECT.startswith('krasnodar-accept-') and scalar("select count(*) from import_batch")=='0'
 r=subprocess.run(['docker','compose','-p',PROJECT,'exec','-T','db','psql','-U','postgres','-d','estate','-v','ON_ERROR_STOP=1','-q'],input=sql,capture_output=True,text=True,encoding="utf-8",cwd=root);assert r.returncode==0
def main():
 s=session();f=form(s,'/form/');n=scalar('select count(*) from lead');o=scalar('select count(*) from notification_outbox')
 write_sql("create function qa_fail_outbox() returns trigger language plpgsql as $$begin raise exception 'Synthetic outbox failpoint';end$$;create trigger qa_fail before insert on notification_outbox for each row execute function qa_fail_outbox();")
 try:
  r=post(s,'/form/',f);assert r.status_code>=400
  assert n==scalar('select count(*) from lead') and o==scalar('select count(*) from notification_outbox')
 finally:write_sql('drop trigger qa_fail on notification_outbox; drop function qa_fail_outbox();')
 assert post(s,'/form/',f).status_code==302
 changed=dict(f,comment_text='Другое намерение');assert post(s,'/form/',changed).status_code==409
 assert post(s,'/form/',f).status_code==302
 f=form(s,'/1/');f['building']='99999';assert post(s,'/1/',f).status_code==302
 assert scalar("select building_id from lead where intent='"+str(uuid.UUID(f['intent']))+"'")=='1'
 limited=session()
 for i in range(31):
  fr=form(limited,'/form/');assert post(limited,'/form/',fr).status_code==(302 if i<30 else 429)
 out={'outbox_failure_rolled_back_lead':True,'changed_body_conflict':True,'same_body_replayed':True,'source_is_url':True,'per_session_limit':30};(REPORT_DIR/('db-fail-'+PROFILE+'.json')).write_text(json.dumps(out,indent=2));print(json.dumps(out))
if __name__=='__main__':main()
