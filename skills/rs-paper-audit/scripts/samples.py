"""Optional audit of user-authorized samples. Emits aggregate counts, never coordinates."""
import argparse
import csv
import json
from decimal import Decimal as D
from pathlib import Path

def summarize(rows):
    keys=('sample_id','site_id','tile_id','scene_id','image_hash','coords','label_source')
    groups={s:{k:set() for k in keys} for s in ('train','test','validation')}
    counts={s:0 for s in groups}
    for r in rows:
        s=r['split'].strip().lower()
        if s not in groups:
            raise ValueError('split 须为 train、test 或 validation')
        counts[s]+=1
        for k in keys:
            if k=='coords':
                continue
            value=(r.get(k) or '').strip()
            if value and value.lower() not in ('none','null','na','n/a','nan'):
                groups[s][k].add(value)
        if r.get('lat') and r.get('lon'):
            lat,lon=D(r['lat']),D(r['lon'])
            if not (-90<=lat<=90 and -180<=lon<=180):
                raise ValueError('经纬度超界，检查轴序和坐标系')
            groups[s]['coords'].add((lat,lon))
    if not counts['train'] or not (counts['validation'] or counts['test']):
        raise ValueError('至少提供训练及一个验证或测试子集')
    result={}
    for a,b in [('train','test'),('train','validation'),('validation','test')]:
        if not counts[a] or not counts[b]:
            continue
        result[a+' vs '+b]={k:{'unique_a':len(groups[a][k]),'unique_b':len(groups[b][k]),
                              'shared':len(groups[a][k]&groups[b][k]) if groups[a][k] and groups[b][k] else None}
                           for k in keys}
    return dict(rows=counts,comparison=result,note='统计不同值交集。空值表示资料不足；同景、同站或同源不证明样本重复。未检验邻域、跨年与几何相交。')

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('csv',type=Path)
    p.add_argument('output',type=Path)
    a=p.parse_args()
    with a.csv.open(encoding='utf-8-sig',newline='') as f:
        result=summarize(csv.DictReader(f))
    with a.output.open('x',encoding='utf8') as f:
        json.dump(result,f,ensure_ascii=False,indent=2)
