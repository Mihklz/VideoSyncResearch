import hashlib,os,json,datetime,subprocess,shutil,sys
from pathlib import Path
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def cmd(s):return subprocess.check_output(s,shell=True,text=True).strip()
root=Path('artifacts');dst=root/'source'
files=[]
for name in 'server web bench analysis scripts Dockerfile compose.yaml .dockerignore TECH_SPEC.md CHECKLIST.md experiment.json plan.csv protocol_check.py run'.split():
 p=Path(name)
 files.extend([p] if p.is_file() else [q for q in p.rglob('*') if q.is_file() and not set(q.parts)&{'node_modules','.next','__pycache__'} and q.suffix!='.tsbuildinfo'])
hashes={str(p):sha(p) for p in sorted(files)}
digest=hashlib.sha256(json.dumps(hashes,sort_keys=True).encode()).hexdigest()
env=root/'environment.json'
if env.exists():
 old=json.load(open(env))
 if digest!=old['revision'] or sha(Path('video.webm'))!=old['video']:sys.exit('Изменение версии. Используйте отдельный каталог.')
else:
 for p in files:
  (dst/p).parent.mkdir(exist_ok=True,parents=True);shutil.copy2(p,dst/p)
 m=json.load(open(next((root/'pilot').glob('*/*/manifest.json'))))
 e=dict(utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),revision=digest,files=hashes,video=sha(Path('video.webm')),generator='sh scripts/video',seed=json.load(open('experiment.json'))['seed'],browser=m['browser'],args=m['args'],system=cmd('sw_vers; uname -m; sysctl hw.memsize hw.ncpu machdep.cpu.brand_string; go version; node -v; npm -v; python3 -V; cd web && npm ls --depth=0').replace(os.getcwd(),'PROJECT'))
 env.write_text(json.dumps(e,indent=2))
print(digest)
