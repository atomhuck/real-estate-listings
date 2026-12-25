"""Paired low-impact read-only workload. Three 2m warmups + 10m measurement windows."""
import sys,time,json,threading,statistics,concurrent.futures,requests,os,datetime,subprocess
from pathlib import Path
from urllib.parse import quote
root=Path(__file__).resolve().parents[2];ports={'django':18441,'spring':18625}
routes=['/','/?name_text='+quote('Тестовый ЖК 1')+'&price__gt=1000','/1/','/form/']
def p95(xs):
 xs=sorted(xs);return xs[min(len(xs)-1,int(.95*len(xs)))]
def one(duration):
 end=time.monotonic()+duration
 def worker(i):
  s=requests.Session();s.trust_env=False;data={(app,k):[] for app in ports for k in range(4)};errors=0;j=i
  while time.monotonic()<end:
   starts=time.monotonic();k=j%4; order=list(ports) if (j//4+i)%2==0 else list(reversed(ports))
   for app in order:
    a=time.perf_counter()
    try:
     r=s.get('http://127.0.0.1:'+str(ports[app])+routes[k],timeout=5);errors+=int(r.status_code!=200)
    except requests.RequestException:errors+=1
    data[app,k].append((time.perf_counter()-a)*1000)
   j+=1;time.sleep(max(0,1.0-time.monotonic()+starts))
  s.close();return data,errors
 with concurrent.futures.ThreadPoolExecutor(10) as ex:res=list(ex.map(worker,range(10)))
 return {'errors':sum(x[1] for x in res),'samples':{app:[sum(len(x[0][app,k]) for x in res) for k in range(4)] for app in ports},'p95ms':{app:[round(p95([v for x in res for v in x[0][app,k]]),3) for k in range(4)] for app in ports}}
def main():
 if os.environ.get('ESTATE_FULL_ACCEPTANCE')!='2' or not (root/'reports/final-benchmark-ready').is_file():print('Deferred: waiting for final artifact');return
 report={'users':10,'think_s':1,'paired':True,'routes':routes,'warmup_sec':120,'sample_sec':600,'runs':[],'note':'Synthetic Django/MySQL 8.4 (Gunicorn 10 threads, PyMySQL) and Spring/PostgreSQL 17 on the same host. Not a production benchmark.'};path=root/'reports/load.json'
 def now():return datetime.datetime.now(datetime.timezone.utc).isoformat()
 def image(project):
  cid=subprocess.check_output(['docker','compose','-p',project,'ps','-a','-q','web'],cwd=root,text=True).strip()
  assert cid
  return subprocess.check_output(['docker','inspect','--format','{{.Image}}',cid],text=True).strip()
 from bs4 import BeautifulSoup
 client=requests.Session();client.trust_env=False
 observed=[len(BeautifulSoup(client.get('http://127.0.0.1:'+str(port)+routes[1],timeout=10).content,'html.parser').select('.property-card')) for port in ports.values()]
 assert observed[0]>0 and observed[0]==observed[1],('filter fixture mismatch',observed)
 report['filtered_cards_at_start']=observed[0]
 build=image('krasnodar-spring-demo')
 for profile in ('accept-a','accept-b'):
  proof=json.loads((root/'reports'/('accept-'+profile+'.json')).read_text());assert proof['result']=='PASS' and image(proof['project'])==build
 report.update(started_utc=now(),artifact_matches_both_clean_runs=True)
 for n in range(3):
  report.update(round=n+1,phase='warmup',phase_started_utc=now());path.write_text(json.dumps(report,indent=2));warm=one(120)
  report.update(phase='measurement',phase_started_utc=now());path.write_text(json.dumps(report,indent=2));r=one(600);r['warmup_errors']=warm['errors'];report['runs'].append(r);path.write_text(json.dumps(report,indent=2));print('sample',n+1,'errors',r['errors'],flush=True)
 med={a:[statistics.median(r['p95ms'][a][k] for r in report['runs']) for k in range(4)] for a in ports};report['median_p95_ms']=med;report['within_10pct']=[med['spring'][k]<=med['django'][k]*1.1 for k in range(4)];report['phase']='complete';report['finished_utc']=now();report['SC06']=all(report['within_10pct']) and all(r['errors']==0 for r in report['runs']);path.write_text(json.dumps(report,indent=2));print('SC06',report['SC06'])
if __name__=='__main__':main()
