"""Multi-observation checks and page-local numeric navigation."""
from itertools import combinations
from decimal import Decimal as D
import re
import unicodedata

if __package__:
    from .checks import number, unit, compare_value, ASK, BAD, OK, EDGE
else:
    from checks import number, unit, compare_value, ASK, BAD, OK, EDGE


def classify(t,state):
    if t.get('comparable') is False or t.get('verified') is not True:
        return ASK
    if state==BAD and t.get('approximate'):
        return ASK
    return state


def points(o):
    value=o['value']
    if isinstance(value,list):
        if len(value)!=2:
            raise ValueError('范围须为两个端点')
        a,b=map(number,value)
        if a>b:
            raise ValueError('请核对范围次序')
        return a,b
    return (number(value),)


def fraction(a,b,ea,eb,reported):
    if b<=eb:
        return ASK,'分母接近零'
    value=100*a/b
    uncertainty=100*(ea+abs(a/b)*eb)/(b-eb)
    state=compare_value(value,reported,uncertainty)
    return state,f'{a}/{b} × 100 = {value:.5f}%，原报 {reported}%（输入舍入容差约 {uncertainty:.4f} 个百分点）'


def multi(case):
    for t in case.get('series',[]):
        obs=t['observations']
        if len(obs)<2:
            yield 'C02',t.get('location','—'),ASK,t['metric']+' 缺少第二处证据'
        for l,r in combinations(obs,2):
            loc=l['location']+' ↔ '+r['location']
            a,b=points(l),points(r)
            if len(a)!=len(b) or any(l.get(k,t.get(k))!=r.get(k,t.get(k))
                                      for k in ('scope','unit','split','period','model')):
                yield 'C02',loc,ASK,t['metric']+' 类型、单位或统计口径不一致，跳过'
                continue
            for name,x,y in zip(('下限','上限') if len(a)==2 else ('',),a,b):
                fine,coarse=sorted((x,y),key=unit)
                ux=number(l['step']) if 'step' in l else unit(x)
                uy=number(r['step']) if 'step' in r else unit(y)
                if ux<=0 or uy<=0:
                    raise ValueError('换算精度必须为正')
                state=classify(t,OK if abs(x-y)<=(ux+uy)/2 else compare_value(fine,coarse,unit(fine)/2))
                if l==r or any(q.get('verified') is False or q.get('approximate') or
                               q.get('comparable') is False for q in (l,r)):
                    state=ASK
                yield 'C03' if name else 'C02',loc,state,f"{t['metric']} {name} {x} 与 {y}，差 {abs(x-y)}，显示步长 {ux}、{uy}"
    for t in case.get('balances',[]):
        loc=t['location']
        if 'parts' in t:
            parts=list(map(number,t['parts']))
            if len(parts)<2:
                yield 'A04',loc,ASK,'分项不足'
                continue
            est=sum(parts)
            steps=list(map(number,t['steps'])) if 'steps' in t else list(map(unit,parts))
            if len(steps)!=len(parts) or min(steps)<=0:
                raise ValueError('每个分项均需有效步长')
            error=sum(steps)/2
            y=number(t['total'])
            expr=' + '.join(map(str,parts))
        else:
            x,z,y=map(number,(t['before'],t['after'],t['delta']))
            est=z-x
            error=(unit(x)+unit(z))/2
            expr=f'{z} − {x}'
        state=classify(t,compare_value(est,y,error))
        yield 'A04',loc,state,f"{t['metric']} {expr} = {est}，原报 {y}，差 {abs(est-y)}"
    for t in case.get('shares',[]):
        loc=t['location']
        p=number(t['percent'])
        alternatives=''
        if 'parts' in t:
            parts=list(map(number,t['parts']))
            if len(parts)<2 or min(parts)<0 or not 0<=t['index']<len(parts):
                raise ValueError('组成项或下标不合法')
            a=parts[t['index']]
            b=sum(parts)
            ea,eb=unit(a)/2,sum(map(unit,parts))/2
        elif 'stable' in t:
            g,h,s=[number(t[k]) for k in ('gain','loss','stable')]
            if min(g,h,s)<0:
                raise ValueError('增、减、稳定须为非负面积')
            a={'gain':g,'loss':h}[t['numerator']]
            options={'initial':[s,h],'final':[s,g],'union':[s,h,g]}
            if t.get('basis') not in options:
                yield 'A05',loc,ASK,'未确认分母'
                continue
            vals=options[t['basis']]
            b=sum(vals)
            ea,eb=unit(a)/2,sum(map(unit,vals))/2
            alternatives='；其他分母试算 '+', '.join(
                f'{k} {100*a/sum(v):.3f}%' for k,v in options.items() if k!=t['basis'] and sum(v)>0)
        else:
            a,b=number(t['part']),number(t['whole'])
            ea,eb=unit(a)/2,unit(b)/2
        state,text=fraction(a,b,ea,eb,p)
        yield 'A05',loc,classify(t,state),t['metric']+' '+text+alternatives


MARKERS=re.compile(r'RMSE(?:\s*\((?:CAL|LOO|CV|VAL)\))?|MAE|R2\b|Kappa|F1|OA\b|PA\b|UA\b|'
                   r'accuracy|biomass|height|carbon|area|range|increase|decreas\w*|gain|loss|'
                   r'总体精度|精度|生物量|碳储量|面积|高度|占比|减少|增长|下降|合计|变化|AGB|'
                   r'百分比|%|km2|hm2|公顷|hectares?|\bha\b|t/ha',re.I)
NUM=re.compile(r'(?<![\w.])[-+]?\d+(?:\.\d+)?(?!\d)',re.ASCII)


def normalize(text):
    text=re.sub(r'(?<=\.\d{3})[\u00a0\u202f](?=\d{1,3}\b)','',text)
    text=unicodedata.normalize('NFKC',text).replace('−','-')
    text=re.sub(r'(?<=\d)[∙·](?=\d)','.',text)
    text=re.sub(r'(?<![\d.])(\d{1,3})[ \t](\d{3})(?=(?:\.\d+)?\s*(?:ha\b|hm2|km2|公顷))',r'\1\2',text,flags=re.I)
    text=re.sub(r'(?<=\d),(?=\d{3}(?:[.,\s%]|$))','',text)
    return re.sub(r'\s+',' ',text).strip()


def numeric_page(page):
    """Index blocks rather than joining unrelated PDF columns. Raw fragments stay local."""
    found=[]
    for block in page.get_text('blocks'):
        if block[6]!=0:
            continue
        text=normalize(block[4])
        for m in NUM.finditer(text):
            window=text[max(0,m.start()-55):m.end()+55]
            labels=list(dict.fromkeys(v.group().lower() for v in MARKERS.finditer(window)))
            if not labels and '.' not in m.group():
                continue
            found.append(dict(page=page.number+1,block=block[5],value=m.group(),
                              tags=labels,context=window))
    return found


AREA=re.compile(r'(?<![\d.])(\d+(?:\.\d+)?)\s*(hectares?|ha\b|hm2|km2|公顷|平方千米)',re.I)
PERCENT=re.compile(r'(\d+(?:\.\d+)?)\s*%')


def share_candidates(text):
    """Generate review prompts only. An exhaustive partition is a semantic claim."""
    text=normalize(text)
    if not re.search(r'account(?:ing|s|ed)? for|proportion|of (?:the )?total|占|比重',text,re.I):
        return
    for pct in PERCENT.finditer(text):
        matches=[m for m in AREA.finditer(text) if abs(m.start()-pct.start())<=245]
        if not 2<=len(matches)<=10:
            continue
        units={('km2' if m[2].lower() in ('km2','平方千米') else 'ha') for m in matches}
        if len(units)>1:
            continue
        idx=min(range(len(matches)),key=lambda i:abs(matches[i].end()-pct.start()))
        if abs(matches[idx].end()-pct.start())>100:
            continue
        parts=[m[1] for m in matches]
        den=sum(map(D,parts))
        if den:
            yield dict(parts=parts,nearest_index=idx,percent=pct[1],unit=units.pop(),
                       trial_shares=[str(round(100*D(v)/den,4)) for v in parts],verified=False,
                       context=text[max(0,pct.start()-245):pct.end()+245])


RANGE_UNIT=r'(?:mg\s*/\s*ha|t\s*/\s*ha|(?:mg|t)\s*[·.]?\s*ha\s*[-−]1|km2|hm2|ha\b|m\b|%|公顷|米)'
RANGE=re.compile(r'(?<![\d.])(\d+(?:\.\d+)?)\s*('+RANGE_UNIT+r')?\s*(?:to\b|至|到|[-–—~～])\s*'
                 r'(\d+(?:\.\d+)?)\s*('+RANGE_UNIT+r')',re.I)


def range_key(s):
    return re.sub(r'\s+','',s).replace('−','-')


def ranges(text):
    text=normalize(text)
    for m in RANGE.finditer(text):
        if m[2] and range_key(m[2])!=range_key(m[4]):
            continue
        if D(m[1])>=D(m[3]):
            continue
        yield dict(value=[m[1],m[3]],unit=range_key(m[4]),
                   context=text[max(0,m.start()-68):m.end()+68])


def range_pairs(values):
    # Match a common endpoint, never infer that the underlying populations agree.
    for i,j in combinations(range(len(values)),2):
        a,b=values[i],values[j]
        if a['unit']!=b['unit'] or a['location']==b['location']:
            continue
        matches=[D(x)==D(y) for x,y in zip(a['value'],b['value'])]
        if sum(matches)==1:
            yield dict(indices=[i,j],different='upper' if matches[0] else 'lower',verified=False)


ORIGIN_MARKERS = {
    'N01': r'\bn\s*=\s*\d|(?:validation|test|reference)\s+(?:samples?|points?|sites?)|验证样[点本]|实测样地',
    'N02': r'\d\s*±\s*\d|standard deviation|标准差|\bmean\s*[\(\[]?SD\b',
    'N03': r'\b(?:digital numbers?|DN|scale factor|quantization)\b|量化步长|缩放因子|测量精度',
    'N04': r'\bNDVI\b|归一化植被指数',
    'N06': r'\b(?:RAND(?:ARRAY|BETWEEN)?|runif|rnorm|randn|randint)\s*\('
           r'|\b(?:np|numpy|random)\.random\b|\brandom number generator\b|随机数(?:生成|函数)',
}


def origin_candidates(text):
    """Navigation only. Do not pool unrelated numbers or infer missing sample sizes."""
    text = normalize(text)
    for rule, pattern in ORIGIN_MARKERS.items():
        hit = re.search(pattern, text, re.I)
        if hit:
            yield dict(rule=rule, context=text[max(0, hit.start()-55):hit.end()+55], verified=False)


def numeric_index(doc):
    entries=[]
    groups={}
    candidates=[]
    intervals=[]
    origins=[]
    for page in doc:
        for block in page.get_text('blocks'):
            if block[6]==0:
                origins.extend(dict(page=page.number+1, block=block[5], **c)
                               for c in origin_candidates(block[4]))
                for pair in ranges(block[4]):
                    intervals.append(dict(location=f'p{page.number+1} block {block[5]}',**pair))
                for c in share_candidates(block[4]):
                    candidates.append(dict(location=f'p{page.number+1} block {block[5]}',**c))
        for item in numeric_page(page):
            for tag in item['tags']:
                groups.setdefault(tag,[]).append(len(entries))
            entries.append(item)
    return dict(entries=entries,groups=groups,share_candidates=candidates,origin_candidates=origins,
                intervals=intervals,range_candidates=list(range_pairs(intervals)),
                mode='仅作定位。页码从1开始，groups 为 entries 的零基下标。占比试算假设各分项互斥完备，须核实。')
