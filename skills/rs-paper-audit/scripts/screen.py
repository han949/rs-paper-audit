"""Local triage. Similarity is a review lead, never a finding of misconduct."""
from pathlib import Path
import argparse
import collections
import json
import re
import hashlib
import pymupdf
if __package__:
    from .links import Links
    from .audit import audit, VERSION, ORIGIN_NOTE
else:
    from links import Links
    from audit import audit, VERSION, ORIGIN_NOTE

SIGNALS={
    'D 数据源与日期':r'Sentinel|Landsat|MODIS|GEDI|GF[- ]?\d|高分|传感器|COPERNICUS/',
    'G 空间与掩膜':r'EPSG|UTM|projection|resampl|registration|mask|投影|重采样|掩膜|配准',
    'T 时间与预处理':r'tidal|tide|phenolog|cloud|filtering|composite|潮位|物候|云量|滤波|合成',
    'V 独立性与泄漏':r'train|validation|holdout|cross.validation|patch|验证|训练|随机划分',
    'M 精度与选择性报告':r'accuracy|kappa|confusion|精度|混淆矩阵|消融|ablation',
    'R 回归与不确定性':r'RMSE|MAE|R[²2]\s*=|回归|置信区间|confidence interval',
    'A 面积与变化':r'hectare|km[²2]|hm[²2]|面积|land.cover change|net change',
    'F 图像与标注':r'figure\s*\d|fig\.\s*\d|图\s*\d',
    'P 来源与可复现':r'data availability|code availability|github\.com|数据可用|利益冲突|funding|retract|correction'
}

def screen(out,ready):
    links=Links()
    cases={}
    for q in ready:
        path=out/q['folder']/'case.json'
        if path.exists():
            cases[q['folder']]=json.loads(path.read_text(encoding='utf-8-sig'))
    family=sum(t.get('kind')=='association' for c in cases.values() for t in c.get('origin_checks',[]))
    images=collections.defaultdict(set)
    texts=collections.defaultdict(set)
    flags=[]
    for q in ready:
        d=out/q['folder']
        index=json.loads((d/'index.json').read_text(encoding='utf8'))
        pages=collections.defaultdict(list)
        with pymupdf.open(q['file']) as doc:
            for page in doc:
                links.add_page(q['folder'],page)
                n=page.number+1
                s=(d/f'p{n}.txt').read_text(encoding='utf8')
                for k,p in SIGNALS.items():
                    if re.search(p,s,re.I):
                        pages[k].append(n)
                for item in page.get_image_info(hashes=True):
                    box=pymupdf.Rect(item['bbox']) & page.rect
                    if min(item['width'],item['height'])>=220 and box.get_area()>=0.012*page.rect.get_area():
                        images[item['digest'].hex()].add((q['folder'],n))
                if n>1 and not re.search(r'(?im)^\s*(?:references|参考文献)\s*$',s):
                    for block in page.get_text('blocks'):
                        line=re.sub(r'\W','',block[4]).casefold()
                        boilerplate=line.startswith(('disclaimerpublisher','openaccessthisarticleislicensed')) or 'thisarticleisanopenaccessarticledistributed' in line
                        if len(line)>=180 and not boilerplate:
                            texts[hashlib.sha256(line.encode()).hexdigest()].add((q['folder'],n))
        info=dict(pages=pages,topics=index.get('topics',[]),review_pages=[v['page'] for v in index['pages'] if v['review']],
                  retraction_metadata=q.get('is_retracted'),status='仅定位候选页，未判定真伪')
        (d/'triage.json').write_text(json.dumps(info,ensure_ascii=False,indent=2),encoding='utf8')
        if q.get('is_retracted'):
            flags.append(dict(type='撤稿元数据待核原公告',id=q['id']))
    for kind,pool in [('相同嵌入图像',images),('相同长文本块',texts)]:
        for digest,sites in pool.items():
            if len(sites)>1 and (pool is images or len({v[0] for v in sites})>1):
                flags.append(dict(type=kind,digest=digest,locations=sorted(sites)))
    (out/'leads.json').write_text(json.dumps(flags,ensure_ascii=False,indent=2),encoding='utf8')
    report=['# 本地筛查与复核队列','检查同一图幅、图例、版本、预印本和引用关系后再解释复用。撤稿标记须读原公告。']
    for q in ready:
        d=out/q['folder']
        result='待模型读原页'
        if q['folder'] in cases:
            data=cases[q['folder']]
            if data.get('sha256')!=q['sha256']:
                result='输入指纹不符，跳过'
            else:
                if any(t.get('kind')=='association' for t in data.get('origin_checks',[])):
                    data['association_tests']=max(family, data.get('association_tests',0))
                rows=audit(data)
                links.add_case(q['folder'],data)
                (d/'findings.json').write_text(json.dumps(dict(version=VERSION,case=data,findings=rows),ensure_ascii=False,indent=2),encoding='utf8')
                note=ORIGIN_NOTE+'\n\n' if data.get('origin_checks') else ''
                (d/'report.md').write_text(note+'\n\n'.join('**{rule} · {status}** {location} {detail}'.format(**v) for v in rows),encoding='utf8')
                result='[数值结果]('+d.name+'/report.md)'
        report.append(f"- {q['title']} · [候选页]({d.name}/triage.json) · {result}")
    links.write(out)
    report.insert(1,'[跨论文证据对照](links.md)')
    (out/'review-queue.md').write_text('\n\n'.join(report),encoding='utf8')

if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('out',type=Path)
    out=ap.parse_args().out
    ready=[q for q in json.loads((out/'queue.json').read_text(encoding='utf8')) if q['status']=='已索引待核查']
    for q in ready:
        if hashlib.sha256(Path(q['file']).read_bytes()).hexdigest()!=q['sha256']:
            raise ValueError('原始 PDF 指纹变化，请新建批次')
    screen(out,ready)
