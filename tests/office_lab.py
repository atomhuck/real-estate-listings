"""Local-only fixture preflight. Never use these browser tests with imported or external data."""
from pathlib import Path
import os,subprocess,re
def _cmd(*args):
 return subprocess.check_output(args,encoding='utf-8',errors='strict',stderr=subprocess.DEVNULL).strip()
def fixture(d):
 port=int(os.environ.get('OFFICE_TEST_PORT','18561'));project=os.environ.get('OFFICE_TEST_PROJECT','krasnodar-admin-ui-20261225')
 if not 18400<=port<=18699 or not re.fullmatch(r'krasnodar-[a-z0-9-]+',project):raise ValueError('Unknown local QA target')
 if os.environ.get('DOCKER_HOST') and not os.environ['DOCKER_HOST'].startswith(('npipe:','unix:')):raise ValueError('Remote Docker forbidden')
 ctx=_cmd('docker','context','show')
 if not _cmd('docker','context','inspect',ctx,'--format','{{.Endpoints.docker.Host}}').startswith(('npipe:','unix:')):raise ValueError('Remote context forbidden')
 def container(service):
  ids=_cmd('docker','ps','-q','--filter','label=com.docker.compose.project='+project,'--filter','label=com.docker.compose.service='+service).splitlines()
  if len(ids)!=1:raise RuntimeError('Expected one local fixture service')
  return ids[0]
 if _cmd('docker','port',container('edge'),'8080/tcp')!='127.0.0.1:'+str(port):raise RuntimeError('Loopback target mismatch')
 if _cmd('docker','exec',container('db'),'psql','-U','postgres','-d','estate','-Atc','select count(*) from import_batch')!='0':raise RuntimeError('Refusing to run browser QA against imported data')
 cache=d/'tools-cache'/'playwright'

 if cache.is_dir(): os.environ.setdefault('PLAYWRIGHT_BROWSERS_PATH',str(cache))
 elif os.environ.get('PLAYWRIGHT_BROWSERS_PATH') and not Path(os.environ['PLAYWRIGHT_BROWSERS_PATH']).exists(): os.environ.pop('PLAYWRIGHT_BROWSERS_PATH',None)
 secret=Path(os.environ.get('OFFICE_TEST_SECRETS',d/'.local-secrets'))/'bootstrap'
 return 'http://127.0.0.1:'+str(port),secret.read_text('utf-8')
