"""Reference calculations and deterministic run order. No browser data here."""
import argparse
import csv
import json
import math
import random
from pathlib import Path
from itertools import product
from statistics import median

ROOT = Path(__file__).resolve().parent
C = json.loads((ROOT / 'experiment.json').read_text(encoding='utf-8'))
FIELDS = ['series','order','blockId','runId','clients','maxOneWayMs','repeat','method']

def plan():
    rng = random.Random(C['seed'])
    order = 0
    for series, counts in [('core', C['coreClients']), ('extension', C['extensionClients'])]:
        blocks = list(product(counts, C['maxAddedOneWayMs'], range(1, C['repeats'] + 1)))
        rng.shuffle(blocks)
        for n, delay, rep in blocks:
            block = f'{series}-n{n}-d{delay}-r{rep}'
            methods = C['methods'].copy()
            rng.shuffle(methods)
            for method in methods:
                order += 1
                yield [series,order,block,block+'-'+method,n,delay,rep,method]

def correction(error):
    if abs(error) <= C['deadbandMs']:
        return ('keep',1.0)
    if abs(error) > C['hardSeekMs']:
        return ('seek',1.0)
    bound = C['maxRateDelta']
    return ('rate',1 + max(-bound,min(bound,C['gainPerSec'] * error / 1000)))

def p95(xs):
    if not xs:
        raise ValueError('no observations')
    return sorted(xs)[math.ceil(.95 * len(xs))-1]

def decision(rows):
    # rows: (D, C-minus-reference) from complete paired blocks of the core series
    by_level = {d:[diff for level,diff in rows if level == d]
                for d in C['maxAddedOneWayMs'] if d > 0}
    if any(len(v)<3 for v in by_level.values()):
        return 'insufficient'
    return 'supported' if sum(median(v)<0 for v in by_level.values())>=3 else 'not_supported'

def check():
    for err, expected in [(50,('keep',1)),(80,('rate',1.04)),(-180,('rate',.95)),
                          (250,('rate',1.05)),(251,('seek',1)),(-251,('seek',1))]:
        assert correction(err)==expected
    e = 180.0
    for i in range(30):
        action, speed = correction(e)
        assert action=='rate'
        e -= (speed-1) * C['controlMs']
    assert correction(e)[0]=='keep' and 48 < e < 49
    assert p95(range(1,21))==19
    assert decision([])=='insufficient'
    assert decision([(d,0) for d in [50,100,200,500]]*3)=='not_supported'
    assert decision([(50,-1),(100,-1),(200,-1),(500,1)]*3)=='supported'
    assert sum((b-a)*1000//C['gridMs'] for a,b in C['steadyWindowsSec'])==270
    rows=list(plan())
    assert len({r[3] for r in rows})==len(rows)==225
    assert sum(r[0]=='core' for r in rows)==75
    assert all(len({r[2] for r in rows[i:i+3]})==1 and
               {r[-1] for r in rows[i:i+3]}=={'A','B','C'} for i in range(0,len(rows),3))
    print(f'Protocol checks passed. Model only: 30 steps, {e:.3f} ms residual.')

if __name__=='__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--export',action='store_true', help='write a new CSV only if absent')
    args = parser.parse_args()
    check()
    path = ROOT / 'plan.csv'
    if args.export:
        with path.open('x',encoding='utf-8',newline='') as f:
            w = csv.writer(f)
            w.writerow(FIELDS)
            w.writerows(plan())
    with path.open(encoding='utf-8',newline='') as f:
        rows=list(csv.reader(f))
    assert rows==[FIELDS]+[[str(x) for x in row] for row in plan()]
    print('Plan verified: 75 core + 150 extension. No measurements.')

