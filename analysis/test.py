from summary import *
assert spread([10500,10480,10300])==200 and p95(list(range(1,21)))==19 and p95([])==None
assert 13/270<=c['maxMissingFraction']<14/270
g=[dict(ms=i*100,complete=True,spread=0) for i in range(270,360)]
assert recover(g,28000)[0]=='выход не зарегистрирован'
g[10]['spread']=200;g[18]['complete']=False
assert recover(g,28000)[1]==900
g[0]['complete']=False
assert recover(g,28000)[1] is None
assert quart([1,2,3,4],.25)==1.75
print('OK')
