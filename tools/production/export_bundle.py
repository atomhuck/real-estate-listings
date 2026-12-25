"""Export exactly the approved local production images. No credentials, configs, project context or transfer."""
from pathlib import Path
import argparse,hashlib,json,subprocess,re,shutil,os
ROOT=Path(__file__).resolve().parents[2]
def docker(*args):return subprocess.check_output(['docker',*args],text=True,encoding='utf8').strip()
def sha(path):
 with path.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def main():
 p=argparse.ArgumentParser();p.add_argument('--output',required=True,type=Path);p.add_argument('--confirm',required=True,choices=['EXPORT-LOCAL-VERIFIED-IMAGES']);a=p.parse_args()
 lock=ROOT/'ops/production/production-image-lock.json'
 if not lock.is_file():raise SystemExit('Final explicit production image lock required')
 data=json.loads(lock.read_text('utf8'));images=data['images'];assert set(images)=={'web','db','edge'}
 out=a.output.resolve();assert a.output.is_absolute() and not out.exists() and not out.is_relative_to(ROOT.resolve()),'Choose a fresh absolute bundle directory outside the source tree'
 if os.environ.get('DOCKER_HOST') and not os.environ['DOCKER_HOST'].startswith(('npipe:','unix:')):raise SystemExit('Remote Docker rejected')
 assert docker('context','inspect',docker('context','show'),'--format','{{.Endpoints.docker.Host}}').startswith(('npipe:','unix:'))
 total=0;tags=[]
 for item in images.values():
  tag=item['tag'];expected=item['id'];assert re.fullmatch(r'sha256:[a-f0-9]{64}',expected)
  obj=json.loads(docker('image','inspect',tag))[0];assert obj['Id']==expected and obj['Architecture']=='amd64' and obj['Os']=='linux'
  total+=int(obj['Size']);tags.append(tag)
 assert out.parent.is_dir() and shutil.disk_usage(out.parent).free>3*1024**3+total,'Insufficient local disk reserve'
 out.mkdir()
 try:
  subprocess.run(['docker','save','-o',str(out/'stack.tar'),*tags],check=True,stdout=subprocess.DEVNULL,stderr=subprocess.PIPE)
  shutil.copyfile(lock,out/'images.lock.json')
  files=('stack.tar','images.lock.json')
  (out/'SHA256SUMS').write_bytes(''.join(sha(out/n)+'  '+n+'\n' for n in files).encode('ascii'))
  if os.name!='nt':
   out.chmod(0o700)
   for n in (*files,'SHA256SUMS'):(out/n).chmod(0o600)
  print('Verified local image bundle prepared. No transfer, secrets, DB or deploy config included.')
 except Exception:
  print('Bundle generation failed; partial directory is not an approved release bundle. No transfer performed.')
  raise
if __name__=='__main__':main()
