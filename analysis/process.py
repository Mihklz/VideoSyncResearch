import sys,json,csv,math,bisect
from pathlib import Path
from statistics import mean,median
c=json.load(open(Path(__file__).resolve().parents[1]/'experiment.json'))
def write(file,rows):
 with open(file,'w') as f:
  w=csv.DictWriter(f,list(dict.fromkeys(k for r in rows for k in r)))
  w.writeheader();w.writerows(rows)
def read(p):return json.loads(p.read_text())
def p95(xs):return sorted(xs)[math.ceil(.95*len(xs))-1] if xs else None
def spread(xs):return max(xs)-min(xs)
def process(d,save=False):
 m=read(d/'manifest.json');T=m.get('T',0);errors=m['errors'][:];n=int(m['clients'])
 data={k:[] for k in ['samples','queue','events','clocks']};streams=[]
 for i in range(n):
  path=d/f'{i}.json'
  if not path.exists():errors.append('client');continue
  x=read(path)
  def estimate(phase):
   a=[p for p in x['clocks'] if p['channel']=='observer' and p['phase']==phase]
   b=sorted([p for p in a if 0<=p['rtt']<=c['maxMeasurementRttMs']],key=lambda p:p['rtt'])
   if len(b)<c['minClockProbes']:errors.append('clock')
   return mean((p['t0']+p['t3'])/2 for p in a),median(p['theta'] for p in b[:3])
  a,u=estimate('before');b,v=estimate('after')
  for k,rows in x.items():
   for j,r in enumerate(rows):
    r.update(clientId=i,index=j,runId=m['runId'],attempt=m['attempt'])
    if 'localMs' in r:
     t=r['localMs'];r['ms']=t+u+(v-u)*min(1,max(0,(t-a)/(b-a)))-T
    data[k].append(r)
  streams.append(x['samples'])
  cmds=[r for r in x['events'] if r['action']=='state' and r['reason'] in ('play','pause','seek')]
  if len(cmds)!=len(c['commands']) or any(r['reason']!=q['action'] or abs(r['anchorServerMs']-T-q['sec']*1000)>100 for r,q in zip(cmds,c['commands'])):errors.append('command')
  if any(r['action'] in ('disconnect','error') or r['result']!='ok' for r in x['events']):errors.append('api')
 if save:
  for k,rows in data.items():
   if k=='events':(d/'events.jsonl').write_text(''.join(json.dumps(r)+'\n' for r in rows))
   else:write(d/(k+'.csv'),rows)
 shift=[r['ms'] for r in data['events'] if r['reason']=='disturbance']
 t0=c['disturbance']['sec']*1000
 if len(shift)!=1 or abs(shift[0]-t0)>100:errors.append('shift')
 times=[[r['ms'] for r in s] for s in streams]
 grid=[]
 for t in range(0,c['trialSec']*1000,c['gridMs']):
  row=dict(runId=m['runId'],attempt=m['attempt'],ms=t,steady=any(a*1000<=t<b*1000 for a,b in c['steadyWindowsSec']))
  ps=[];ts=[];rates=[]
  for i,s in enumerate(streams):
   j=bisect.bisect_left(times[i],t)
   if not s:continue
   r=min(s[max(0,j-1):j+1],key=lambda r:abs(r['ms']-t));off=r['ms']-t
   row[f'offset{i}']=off;row[f'index{i}']=r['index']
   if abs(off)<=c['nearestToleranceMs']:
    ps.append(r['positionMs']);ts.append(r['ms']);rates.append(r['rate']!=1)
  ok=len(ps)==n
  row.update(complete=ok,spread=spread(ps) if ok else None,skew=spread(ts) if ok else None,rateShare=mean(rates) if ok else None,tight=ok and all(abs(z-t)<=15 for z in ts))
  grid.append(row)
 steady=[r for r in grid if r['steady']]
 missing=sum(not r['complete'] for r in steady)
 if missing>len(steady)*c['maxMissingFraction']:errors.append('missing')
 status=dict(valid=not errors,reason=','.join(errors),missing=missing,shift=shift[0] if shift else None)
 if save:(d/'status.json').write_text(json.dumps(status));print(status)
 return m,status,grid,data
if __name__=='__main__':process(Path(sys.argv[1]),True)
