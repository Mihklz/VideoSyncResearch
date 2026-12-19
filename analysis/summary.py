from process import *
from collections import defaultdict,Counter
root=Path(sys.argv[1] if len(sys.argv)>1 else 'artifacts')
out=root/'derived';out.mkdir(exist_ok=True)
def recover(g,t):
 if t is None:return 'нет воздействия',None
 def ok(r):return r['complete'] and r['spread']<=c['settledMs']
 if not all(ok(r) for r in g if c['baselineRecoverySec'][0]*1000<=r['ms']<c['baselineRecoverySec'][1]*1000):return 'исходно не синхронизированы',None
 post=[r for r in g if r['ms']>=t]
 if not any(r['complete'] and not ok(r) for r in post):return 'выход не зарегистрирован',None
 k=c['holdMs']//c['gridMs']
 for i in range(len(post)-k+1):
  if all(map(ok,post[i:i+k])):return 'восстановлено',post[i]['ms']-t
 return 'не восстановлено',None
def quart(a,q):
 if not a:return None
 a=sorted(a);x=(len(a)-1)*q;i=int(x)
 return a[i]+(x-i)*(a[math.ceil(x)]-a[i])
def summarize():
 runs=[];grid=[];seen=set()
 for d in sorted((root/'raw').glob('*/*')):
  if not (d/'status.json').exists():continue
  m,status,g,data=process(d)
  n=int(m['clients']);T=m.get('T',0)
  r={k:m[k] for k in ['runId','blockId','order','method','attempt','repeat']}
  r.update(n=n,D=int(m['maxOneWayMs']),**status,included=status['valid'] and m['runId'] not in seen)
  if r['included']:seen.add(m['runId'])
  grid.extend(g)
  full=[z for z in g if z['complete']]
  for key,cond in [('main',lambda z:True),('tight',lambda z:z['tight']),('before',lambda z:z['ms']<c['disturbance']['sec']*1000)]:
   points=[z for z in full if z['steady'] and cond(z)]
   a=[z['spread'] for z in points]
   r[key+'Count']=len(a);r[key+'P95']=p95(a);r[key+'Mean']=mean(a) if a else None;r[key+'Max']=max(a,default=None)
   r[key+'Rate']=mean(z['rateShare'] for z in points) if points else None
  r['skewP95']=p95([z['skew'] for z in full])
  r['rateSeconds']=sum(z['rateShare'] for z in full)*c['gridMs']/1000
  r['rateShare']=mean(z['rateShare'] for z in full) if full else None
  ev=data['events'];within=lambda z:0<=z['ms']<c['trialSec']*1000
  r['auto']=sum(z['reason']=='auto' and within(z) for z in ev)/n
  states=[z for z in ev if z['clientId']==0 and z['action']=='state' and z['reason'] in ['play','seek','pause']]
  r['messages']=sum(z['action']=='state' and within(z) for z in ev)/n
  streams=[[s for s in data['samples'] if s['clientId']==i] for i in range(n)]
  for z in full:
   if not z['steady'] or not states:continue
   def error(s):
    t=T+s['ms'];a=next(a for a in reversed(states) if a['anchorServerMs']<=t)
    return abs(a['anchorMs']+(t-a['anchorServerMs'] if a['playing'] else 0)-s['positionMs'])
   z['errorMax']=max(error(s[z[f'index{i}']]) for i,s in enumerate(streams))
  r['errorMax']=max((z['errorMax'] for z in full if z['steady'] and 'errorMax' in z),default=None)
  r['outcome'],r['recoveryMs']=recover(g,r['shift'])
  runs.append(r)
 write(out/'grid.csv',grid);write(out/'runs.csv',runs)
 write(out/'coverage.csv',[{k:r[k] for k in ['runId','attempt','mainCount','tightCount','beforeCount','skewP95']} for r in runs])
 write(out/'exclusions.csv',[r for r in runs if not r['included']] or []) 
 groups=defaultdict(list);blocks=defaultdict(dict)
 for r in runs:
  if r['included']:
   groups[r['n'],r['D'],r['method']].append(r);blocks[r['blockId']][r['method']]=r
 cells=[]
 for (n,D,m),rows in sorted(groups.items()):
  cell=dict(n=n,D=D,method=m,count=len(rows))
  for key in list(rows[0])[list(rows[0]).index('mainCount'):]:
   if key=='outcome':continue
   a=[r[key] for r in rows if r[key]!=None]
   for q in [.25,.5,.75]:cell[key+str(int(q*100))]=quart(a,q)
  cells.append(cell)
 write(out/'cells.csv',cells)
 pairs=[]
 for block,b in blocks.items():
  if len(b)!=3:continue
  A,B,C=[b[k] for k in 'ABC']
  p=dict(block=block,n=C['n'],D=C['D'],first=all(r['attempt']==1 for r in b.values()),delta2=C['auto']-B['auto'])
  for k in ('main','tight','before'):
   key=k+'P95';p[k]=C[key]-A[key] if None not in [C[key],A[key]] else None
  pairs.append(p)
 write(out/'pairs.csv',pairs)
 sens=[]
 for n in sorted(set(r['n'] for r in runs)):
  for k in ['main','tight','before','delta2','first','first2']:
   counts=[];wins=0
   for D in c['maxAddedOneWayMs']:
    key={'first':'main','first2':'delta2'}.get(k,k)
    a=[p[key] for p in pairs if p['n']==n and p['D']==D and p[key]!=None and (not k.startswith('first') or p['first'])]
    sens.append(dict(n=n,D=D,test=k,count=len(a),median=median(a) if a else None,better=sum(x<0 for x in a),equal=a.count(0),worse=sum(x>0 for x in a)))
    if D:counts.append(len(a));wins+=bool(a and median(a)<0)
   print(n,k,counts,wins,'недостаточно данных' if min(counts)<3 else 'поддержана' if wins>=3 else 'критерий не выполнен')
 write(out/'sensitivity.csv',sens)
 print('attempts',len(runs),'valid',len(seen),'blocks',len(pairs),'missing',sum(r['missing'] for r in runs),Counter(r['outcome'] for r in runs if r['included']))
if __name__=='__main__':summarize()
