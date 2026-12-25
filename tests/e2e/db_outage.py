from lab import *
def main():
 assert PROJECT.startswith('krasnodar-accept-') and scalar("select count(*) from import_batch")=='0'
 cmd=['docker','compose','-p',PROJECT];s=session();f=form(s,'/form/');n=scalar('select count(*) from lead')
 try:
  subprocess.run(cmd+['stop','db'],check=True,cwd=root,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
  # Run checks concurrently; a bounded network timeout does not count as a 503.
  def query(p):
   if p=='health':return s.get(BASE+'/actuator/health/readiness',timeout=50,allow_redirects=False).status_code
   c=session();c.cookies.update(s.cookies);return c.post(BASE+'/form/',data=f,timeout=50,allow_redirects=False).status_code
  with concurrent.futures.ThreadPoolExecutor(2) as ex:health,write=ex.map(query,['health','write'])
  assert health==503 and write>=500,(health,write)
 finally:subprocess.run(cmd+['start','db'],check=True,cwd=root,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
 for i in range(50):
  try:
   if get(s,'/actuator/health/readiness').status_code==200:break
  except requests.RequestException:pass
  time.sleep(1)
 assert scalar('select count(*) from lead')==n
 result={'db_outage_readiness':health,'submit_error':write,'new_rows':0,'recovery_http_200':get(s,'/actuator/health/readiness').status_code==200}
 (REPORT_DIR/('db-outage-'+PROFILE+'.json')).write_text(json.dumps(result));print(json.dumps(result))
if __name__=='__main__':main()
