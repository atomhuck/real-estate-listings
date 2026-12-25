from lab import *
import re
def cli(args):
 r=subprocess.run(compose_cmd(PROJECT)+list(args),cwd=root,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,text=True);assert r.returncode==0,('compose',args[0]);return r.stdout.strip()
def wait(sql,wanted,timeout=70):
 end=time.monotonic()+timeout
 while time.monotonic()<end:
  val=scalar(sql)
  if val in wanted:return val
  time.sleep(.5)
 raise AssertionError(('timeout',wanted))
def ready():
 end=time.monotonic()+70
 while time.monotonic()<end:
  try:
   if get(session(),'/actuator/health/readiness').status_code==200:return
  except requests.RequestException:pass
  time.sleep(.6)
 raise RuntimeError('Test worker not ready behind local edge')
def job(marker):
 s=session();fields=form(s,'/form/');fields['comment_text']=marker;i=str(uuid.UUID(fields['intent']))
 assert post(s,'/form/',fields).status_code==302
 return i,"select o.status from notification_outbox o join lead l on l.id=o.lead_id where intent='"+i+"'"
def main():
 assert PROJECT.startswith('krasnodar-accept-') and scalar("select count(*) from import_batch")=='0'
 helper=None;result={}
 try:
  # First isolate the connection-refused path and let it finish before changing workers.
  cli(['stop','mailpit']);_,status=job('SYNTH-REFUSED')
  wait(status,{'RETRY'});assert get(session(),'/actuator/health/readiness').status_code==200
  cli(['start','mailpit']);wait(status,{'SENT'});result['connection_failure_retained_recovered']=True
  # The worker configured to use faultmail serves HTTP itself. New jobs cannot be claimed by the normal worker.
  cli(['stop','web']);cli(['--profile','fault','up','-d','--no-deps','faultmail'])
  helper=cli(['run','--rm','--use-aliases','--no-deps','-d','-e','LAB_FAULT_TEST=true','-e','SPRING_MAIL_HOST=faultmail','web']).splitlines()[-1]
  assert re.fullmatch(r'[0-9a-f]{12,64}',helper);cli(['restart','edge']);ready()
  intent,status=job('SYNTH-DROP');_,temp=job('SYNTH-TEMP');_,perm=job('SYNTH-PERM')
  wait(status,{'UNCERTAIN'});wait(perm,{'FAILED'});wait(temp,{'FAILED'},90)
  assert scalar(perm.replace('o.status','o.attempts'))=='1'
  assert scalar(temp.replace('o.status','o.attempts'))=='5'
  assert cli(['--profile','fault','exec','-T','faultmail','wc','-l','/tmp/accepted']).split()[0]=='1'
  result.update(smtp_data_received_without_ack='UNCERTAIN',permanent_550_attempts=1,temporary_451_attempts=5)
 finally:
  if helper and re.fullmatch(r'[0-9a-f]{12,64}',helper):
   project=subprocess.check_output(['docker','inspect','--format','{{index .Config.Labels "com.docker.compose.project"}}',helper],text=True).strip()
   if project==PROJECT:subprocess.run(['docker','stop',helper],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
  cli(['start','mailpit','web']);cli(['restart','edge'])
 ready()
 from roles import login,act
 owner=login('local-owner',(root/'.local-secrets/bootstrap').read_text());oid=scalar("select o.id from notification_outbox o join lead l on l.id=o.lead_id where l.intent='"+intent+"'");assert oid.isdigit()
 r=act(owner,'/admin/leads/','/admin/leads/'+oid+'/retry',{'confirm':'yes'});assert r.status_code==302;wait(status,{'SENT'})
 assert scalar("select count(*) from audit where action='RETRY_NOTIFICATION' and entity_id="+oid)=='1';result['audited_operator_recovery']=True
 print(json.dumps(result));(REPORT_DIR/('chaos-'+PROFILE+'.json')).write_text(json.dumps(result,indent=2))
if __name__=='__main__':main()
