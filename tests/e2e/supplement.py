from pathlib import Path
import subprocess,sys,os,time
p=sys.argv[1];assert p in ('accept-a','accept-b');stamp=sys.argv[2];assert stamp.isdigit() and 6<=len(stamp)<=12
root=Path(__file__).resolve().parents[2];o=0 if p=='accept-a' else 2;project='krasnodar-'+p+'-'+stamp
env={**os.environ,'APP_PORT':str(18437+o),'MAILPIT_PORT':str(18438+o),'ESTATE_LAB_PROFILE':p,'ESTATE_RUN_STAMP':stamp,'PYTHONIOENCODING':'utf8'}
cmd=['docker','compose','-p',project,'-f','compose.yaml','-f','compose.qa.yaml']
assert (root/'reports/synthetic-recovery'/project/'after.json').is_file(), 'only after a completed clean rehearsal'
def go(cmd):
 r=subprocess.run(cmd,cwd=root,env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT);(root/'reports/supplement-steps.log').open('ab').write(r.stdout[-2000:]);r.check_returncode()
try:
 go(cmd+['up','--no-build','-d','--wait'])
 for f in ['extra_matrix.py','field_history.py','db_outage.py']:go([sys.executable,'tests/e2e/'+f])
 print('Supplemental matrix and database outage passed')
finally:go(cmd+['--profile','restore','--profile','fault','stop'])
