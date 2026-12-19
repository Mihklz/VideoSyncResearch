from pathlib import Path
import hashlib,shutil,tempfile,subprocess,zipfile
a=Path('artifacts')
for p in ['README_RU.md','report_notes.md']:shutil.copy(p,a)
shutil.copytree('docs',a/'docs',dirs_exist_ok=True)
def files():return sorted(p for p in a.rglob('*') if p.is_file() and '__pycache__' not in p.parts and p.name!='.DS_Store')
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
(a/'SHA256SUMS').write_text(''.join(sha(p)+'  '+str(p.relative_to(a))+'\n' for p in files() if p.name!='SHA256SUMS'))
with zipfile.ZipFile('NIR2_evidence.zip','w',8) as z:
 for p in files():z.write(p,p.relative_to(a))
with tempfile.TemporaryDirectory() as t:
 with zipfile.ZipFile('NIR2_evidence.zip') as z:z.extractall(t)
 for line in (Path(t)/'SHA256SUMS').read_text().splitlines():
  h,path=line.split('  ',1);assert sha(Path(t)/path)==h
 subprocess.run(['python3','source/analysis/summary.py','.'],cwd=t,check=True)
 for p in (a/'derived').glob('*.csv'):assert sha(p)==sha(Path(t)/'derived'/p.name)
 print('SHA256 и пересчёт совпали')
