from process import *
for d in sorted(Path('artifacts/pilot').glob('*/*')):
 if not (d/'status.json').exists():continue
 m,status,g,data=process(d)
 print(d,status)
 for i in range(2):
  r=[x['rtt'] for x in data['clocks'] if x['clientId']==i and x['channel']=='work']
  q=[x['actual']-x['planned'] for x in data['queue'] if x['clientId']==i]
  s=[x for x in data['samples'] if x['clientId']==i]
  if not r:continue
  print(i,'RTT min/med/max',*(round(f(r),2) for f in [min,median,max]),'queue excess med/max',round(median(q),2),round(max(q),2),'max gap',max(b['localMs']-a['localMs'] for a,b in zip(s,s[1:])),set(x['visibility'] for x in s))
 print('auto/rate',[(round(x['ms']),x['reason'],round(x['error'] or 0,2),x['rate']) for x in data['events'] if x['reason'] in ('auto','disturbance') or x['action']=='rate'][:5])
 print(g[295],[(x['positionMs'],x['ms']) for x in data['samples'] if abs(x['ms']-29500)<25])
