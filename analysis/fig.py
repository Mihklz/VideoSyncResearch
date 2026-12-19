from summary import *
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
def load(file):return list(csv.DictReader(open(out/(file+'.csv'))))
runs=[r for r in load('runs') if r['included']=='True']
figs=root/'figures';figs.mkdir(exist_ok=True)
def save(name):
 plt.tight_layout()
 for ext in ['svg','png']:plt.savefig(figs/(name+'.'+ext),dpi=300,facecolor='white')
 plt.close()
for n in sorted(set(r['n'] for r in runs)):
 a=[r for r in runs if r['n']==n]
 for key,label in [('mainP95','P95 размаха, мс'),('auto','Автоперемотки на участника'),('rateShare','Доля времени со скоростью ≠ 1')]:
  plt.figure(figsize=(8,4))
  for i,m in enumerate('ABC'):
   xx=[];yy=[]
   for D in c['maxAddedOneWayMs']:
    v=[float(r[key]) for r in a if r['method']==m and int(r['D'])==D]
    if not v:continue
    x=D+(i-1)*6;xx.append(x);yy.append(median(v))
    plt.scatter([x]*len(v),v,alpha=.36,color='black',marker='os^'[i])
    plt.vlines(x,quart(v,.25),quart(v,.75),color='black',lw=3)
   plt.plot(xx,yy,['o-','s--','^:'][i],label=m,color=['#172633','#087a74','#854627'][i])
  plt.xticks(c['maxAddedOneWayMs']);plt.xlabel('Добавочная задержка D, мс');plt.ylabel(label);plt.ylim(bottom=0);plt.legend();plt.title('Участников: '+n)
  save(n+'-'+key)
 blocks={p['block'] for p in load('pairs') if p['n']==n and p['D']=='200'}
 if blocks:
  block=min((r for r in a if r['blockId'] in blocks),key=lambda r:int(r['order']))['blockId']
  plt.figure(figsize=(9,4))
  for r in a:
   if r['blockId']!=block:continue
   g=[z for z in load('grid') if z['runId']==r['runId'] and z['attempt']==r['attempt']]
   plt.plot([int(z['ms'])/1000 for z in g],[float(z['spread'] or 'nan') for z in g],['-','--',':']['ABC'.index(r['method'])],label=r['method'])
  for t in [0,10,20,23,28]:plt.axvline(t,color='grey',lw=.7)
  plt.title(block);plt.xlim(left=0);plt.xlabel('Время, с');plt.ylabel('Размах, мс');plt.legend();save(n+'-trajectory')
 outcomes=sorted(set(r['outcome'] for r in a));plt.figure(figsize=(9,4))
 for i,k in enumerate(outcomes):
  plt.bar([j+i*.2 for j in range(3)],[sum(r['method']==m and r['outcome']==k for r in a) for m in 'ABC'],width=.19,label=k,hatch=['/','x','.','-'][i])
 plt.xticks(range(3),list('ABC'));plt.ylabel('Число запусков');plt.legend(fontsize=8);plt.title('Восстановление · участников: '+n);save(n+'-recovery')
