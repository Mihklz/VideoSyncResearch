from process import *
import csv
plan=list(csv.DictReader(open('plan.csv')))
assert len(plan)==225 and len(set(r['runId'] for r in plan))==225
assert c['protocol']=='nir2-1.0' and c['seed']==231903
assert c['methods']==list('ABC') and c['samplingMs']*2==c['gridMs']==c['controlMs']
assert c['trialSec']==36 and c['snapshotMs']==1000 and c['videoDurationSec']==60
assert c['minClockProbes']<=c['calibrationProbes']==12
assert 0<c['deadbandMs']<c['hardSeekMs'] and c['disturbance']['client']=='last'
assert sum(b-a for a,b in c['steadyWindowsSec'])*1000/c['gridMs']==270
assert all(int(r['maxOneWayMs']) in c['maxAddedOneWayMs'] and int(r['clients']) in c['coreClients']+c['extensionClients'] for r in plan)
