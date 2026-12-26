"""Offline remote sensing claim checks. Python >=3.10."""
import argparse
import hashlib
import json
import re
import unicodedata
from datetime import date
from decimal import Decimal as D
from pathlib import Path
if __package__:
    from .checks import extra, safe, compare_value, orientation, route, EDGE
    from .fulltext import multi, numeric_index
    from .origins import check_origins
    from .random_formulas import write_workbook
else:
    from checks import extra, safe, compare_value, orientation, route, EDGE
    from fulltext import multi, numeric_index
    from origins import check_origins
    from random_formulas import write_workbook

VERSION = '0.4.0'
ORIGIN_NOTE = ('来源核查只检验给定口径下的必要条件和预设关联。'
               '不相容、统计线索或随机函数不能确定数据生成方式或认定科研不端。未触发也不证明真实。')

OK, BAD, ASK, RISK, SKIP = '核查一致','明确矛盾','证据不足','方法风险','未执行'
ROOT = 'https://developers.google.com/earth-engine/datasets/catalog/'
PRODUCTS = {
    'COPERNICUS/S2_SR': ('2017-03-28','L2A'),
    'LANDSAT/LT05/C02/T1_L2': ('1984-03-16','L2'),
    'LANDSAT/LE07/C02/T1_L2': ('1999-05-28','L2'),
    'COPERNICUS/S2': ('2015-06-27','L1C'),
    'COPERNICUS/S2_HARMONIZED': ('2015-06-27','L1C'),
    'COPERNICUS/S2_SR_HARMONIZED': ('2017-03-28','L2A'),
    'LANDSAT/LC08/C02/T1_L2': ('2013-03-18','L2'),
    'LANDSAT/LC09/C02/T1_L2': ('2021-10-31','L2'),
}
ENDS={'LANDSAT/LT05/C02/T1_L2':'2012-05-05','LANDSAT/LE07/C02/T1_L2':'2024-01-19'}
BANDS = {'B2':10,'B3':10,'B4':10,'B8':10,'B11':20,'B12':20}
SNAPSHOT = '2026-12-25'

def audit(case):
    out = []
    def emit(rule, status, detail):
        out.append(dict(rule=rule, status=status, location=loc, detail=detail))
    for section, rule in [('products','D01/D02/D04'),('matrices','M01–02'),('validation','V01')]:
        if not case.get(section):
            loc = '—'
            emit(rule, SKIP, '无可核查输入')
    for p in case.get('products', []):
        loc = p['location']
        key = p.get('id','')
        if key not in PRODUCTS:
            emit('D01/D02/D04', ASK, p.get('note','未定位到支持的集合 ID'))
            continue
        start, level = PRODUCTS[key]
        url = ROOT + key.replace('/','_')
        emit('来源', '目录', f'{key} · {SNAPSHOT} · {url}')
        if p.get('window'):
            a,b = map(date.fromisoformat, p['window'])
            if b < a:
                raise ValueError('观测结束日早于开始日')
            first = date.fromisoformat(start)
            end=ENDS.get(key)
            state = BAD if b < first or (end and str(a)>end) else ASK if a < first or str(b)>(end or SNAPSHOT) else OK
            emit('D01', state, f'{a} 至 {b}，目录始于 {start}，结束日 {end or "未限定"}。跨界须分期查景，未验证当地覆盖。')
        else:
            emit('D01', SKIP, '未指定直接观测日期')
        if p.get('level') and p['level'] not in ('L1C','L2A','L2'):
            emit('D04', ASK, '请先将级别统一为 L1C、L2A 或 L2')
        elif p.get('level'):
            emit('D04', OK if p['level']==level else BAD,
                 f"原集合级别声称 {p['level']}，目录为 {level}。核对实际脚本及后续校正。")
        bands = BANDS if key.startswith('COPERNICUS') else {f'SR_B{i}':30 for i in range(1,8)}
        if key in ENDS:
            bands.pop('SR_B6')
        for band,m in p.get('native_m',{}).items():
            expected = bands.get(band)
            emit('D02', ASK if not expected else OK if expected==m else BAD,
                 f'{band} 声称原生 {m} m，目录 {expected or "未收录该波段"}' + (' m' if expected else ''))
    for t in case.get('matrices',[]):
        loc = t['location']
        if t.get('basis')!='counts':
            emit('M01–02', ASK, '非单次未加权计数或汇总方式待核，停止复算')
            continue
        m = t['cells']
        n = len(m)
        if n<2 or any(len(row)!=n or any(type(x)!=int or x<0 for x in row) for row in m):
            raise ValueError('需要同类同序的非负整数方阵')
        r,c = list(map(sum,m)),list(map(sum,zip(*m)))
        N = sum(r)
        hit = sum(m[i][i] for i in range(n))
        dot = sum(a*b for a,b in zip(r,c))
        emit('M01', '复算', f'计数 {m}，行和 {r}，列和 {c}，N={N}，对角和={hit}')
        if 'sample_counts' in t:
            samples = t['sample_counts']
            if not samples or any(type(x)!=int or x<0 for x in samples):
                raise ValueError('须给出互斥样本组的计数')
            emit('M03', OK if sum(samples)==N else ASK,
                 f"{t['sample_location']} 抽样 {samples} 合计 {sum(samples)}，矩阵 {N}。仅比较数量，核对类别定义和剔除记录。")
        broken = False
        for k,v in [('rows',r),('cols',c),('total',N)]:
            if k in t:
                fail = t[k]!=v
                broken |= fail
                emit('M01', (BAD if t.get('verified') is True else ASK) if fail else OK,
                     f'{k} 原报 {t[k]}，格值求和 {v}' + ('。核对版面和原始记录。' if fail else ''))
        if broken:
            emit('M01', ASK, '边际不符，以下仅按印刷格值试算。先核原表，勿把衍生差异算作独立问题。')
        def compare(name,num,den,s,scale=100,chain=None):
            if s is None:
                return
            if type(s)!=str or not re.fullmatch(r'-?\d+(\.\d+)?',s):
                raise ValueError('指标用十进制字符串保留末位精度')
            if not den:
                emit('M02', ASK, name+' 分母为零')
                return
            x = D(num)*scale/den
            state = ASK if broken else safe(compare_value(x,D(s)),t)
            reason=''
            if state==BAD and chain is not None and compare_value(chain,D(s)) in (OK,EDGE):
                state=EDGE
                reason=f'；用原报 PA、UA 计算为 {chain:.5f}，可能有多步舍入'
            emit('M02',state,f'{name} 原报 {s}，复算 {x:.5f}（{num}/{den} × {scale}）'
                 + (reason or ('，检查截断或二次舍入' if state==EDGE else '')))
        scores = t.get('scores',{})
        if set(scores)-{'OA','Kappa','PA','UA','F1','IoU'}:
            raise ValueError('未知指标')
        compare('OA %',hit,N,scores.get('OA'))
        compare('Kappa',N*hit-dot,N*N-dot,scores.get('Kappa'),1)
        for k in ('PA','UA','F1','IoU'):
            if k not in scores:
                continue
            if len(scores[k])!=n:
                raise ValueError('类别数不符')
            if k in ('PA','UA') and t.get('reference') not in ('rows','cols'):
                emit('M02',ASK,k+' 需确认参考方向')
                continue
            for i,s in enumerate(scores[k]):
                d = m[i][i]
                pa,ua = (r[i],c[i]) if t.get('reference')=='rows' else (c[i],r[i])
                num,den = {'PA':(d,pa),'UA':(d,ua),'F1':(2*d,r[i]+c[i]),'IoU':(d,r[i]+c[i]-d)}[k]
                chain=None
                if k=='F1' and pa and ua and t.get('reference') in ('rows','cols'):
                    pair=[scores.get(key,[None]*n)[i] for key in ('PA','UA')]
                    if None not in pair:
                        u,v=map(D,pair)
                        if u+v>0 and BAD not in (compare_value(D(100*d)/pa,u),compare_value(D(100*d)/ua,v)):
                            chain=2*u*v/(u+v)
                compare(f'{k}[{i+1}] %',num,den,s,chain=chain)
        if not broken and orientation(t,r,c):
            emit('M06',RISK,'互换 PA 与 UA 可解释已配对类别的差异，核对参考轴与指标表头，保留原值。')
    for t,rule,state,detail in extra(case):
        loc=t['location']
        emit(rule,safe(state,t),detail)
    for t in case.get('changes',[]):
        loc = t['location']
        a,b,g = [D(t[k]) for k in ('before','after','gain')]
        if not (0<=a<=100 and 0<=b<=100 and g.is_finite()):
            raise ValueError('指标变化须用百分数')
        def half(x):
            return D(5).scaleb(x.as_tuple().exponent-1)
        limit = half(a)+half(b)
        possible = abs(b-a-g)<=limit+half(g)
        if a<=half(a):
            emit('M04',ASK,'基线接近零，无法稳定估算相对提升')
            continue
        lo = ((b-half(b))/(a+half(a))-1)*100
        hi = ((b+half(b))/(a-half(a))-1)*100
        relative = lo-half(g)<=g<=hi+half(g)
        state = OK if possible or relative else BAD if t.get('verified') is True else ASK
        emit('M04',state,f"{t['metric']} {a}% → {b}%，原报提升 {g}%，差 {b-a} 个百分点，相对变化 {(b-a)*100/a:.4f}%。"+
             ('至少一种解释相容。' if possible or relative else '两种口径均不符，请核对基线。'))
    for rule,loc,state,detail in multi(case):
        emit(rule,state,detail)
    out.extend(check_origins(case))
    for v in case.get('validation',[]):
        loc = v['location']
        state = {'shared':RISK,'overlap':RISK,'unknown':ASK,'separate':OK}[v['relation']]
        emit('V01',state,v['evidence']+'。'+v['followup'])
    return out

def inspect(pdf,folder):
    import pymupdf
    matches = []
    topics=[]
    with pymupdf.open(pdf) as doc:
        (folder/'numbers.json').write_text(json.dumps(numeric_index(doc),ensure_ascii=False),encoding='utf8')
        for i,page in enumerate(doc,1):
            s = unicodedata.normalize('NFKC',page.get_text(sort=True))
            (folder/f'p{i}.txt').write_text(s,encoding='utf8')
            compact = re.sub(r'\s+','',s)
            if i<=2:
                topics.extend(route(compact))
            hits = list(dict.fromkeys(re.findall(
                r'混淆矩阵|误差矩阵|验证样本|验证样点|总体精度|Kappa|confusionmatrix|errormatrix|overallaccuracy|trainingdata|validationdata|COPERNICUS/S2(?:_SR)?(?:_HARMONIZED)?|LANDSAT/LC0[89]/C02/T1_L2',
                compact,re.I)))
            hits.extend(dict.fromkeys(re.findall(r'RMSE|MAE|R[²2]=|转移矩阵|面积变化|生物量|面积减少|transitionmatrix|netchange|COPERNICUS/S2_SR\b|LANDSAT/(?:LT05|LE07)/C02/T1_L2',compact,re.I)))
            matches.append(dict(page=i,hits=hits,review=len(compact)<80))
    return dict(sha256=hashlib.sha256(pdf.read_bytes()).hexdigest(),topics=list(dict.fromkeys(topics)),pages=matches)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('input',type=Path)
    ap.add_argument('output',type=Path)
    args = ap.parse_args()
    f,o = args.input,args.output
    o.mkdir(parents=True,exist_ok=True)
    if f.suffix.lower()=='.xlsx':
        write_workbook(f,o)
        return
    if f.suffix.lower()=='.pdf':
        data = inspect(f,o)
        name = 'index'
    else:
        case = json.loads(f.read_text(encoding='utf-8-sig'))
        rows = audit(case)
        data = dict(version=VERSION,case=case,findings=rows)
        name = 'findings'
        lines = ['# '+case['title'],case.get('source',''),'仅核查列明事项。未核原始数据，不判断作者意图。']
        if case.get('origin_checks'):
            lines.append(ORIGIN_NOTE)
        for row in rows:
            lines.append('**{rule} · {status}**　{location}　{detail}'.format(**row))
        (o/'report.md').write_text('\n\n'.join(lines)+'\n',encoding='utf8')
    (o/(name+'.json')).write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf8')

if __name__=='__main__':
    main()
