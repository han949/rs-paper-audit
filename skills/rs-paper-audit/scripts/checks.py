"""Evidence-level arithmetic for RS Paper Audit. Numbers retain display precision."""
from decimal import Decimal as D, ROUND_DOWN, ROUND_HALF_UP
import re

OK, BAD, ASK, EDGE = '核查一致','明确矛盾','证据不足','末位差异待核'


def number(s):
    if not isinstance(s,str) or not re.fullmatch(r'-?\d+(?:\.\d+)?',s):
        raise ValueError('用十进制字符串保留印刷精度')
    return D(s)


def unit(x):
    return D(1).scaleb(x.as_tuple().exponent)


def compare_value(x, reported, uncertainty=D(0)):
    """Compare independent display intervals, then allow plausible nonstandard rounding."""
    q = unit(reported)
    if abs(x-reported) <= q/2+uncertainty:
        return OK
    intermediate = x.quantize(q/10, rounding=ROUND_HALF_UP)
    if (intermediate.quantize(q, rounding=ROUND_HALF_UP)==reported or
            x.quantize(q, rounding=ROUND_DOWN)==reported):
        return EDGE
    return BAD


def safe(status,t):
    return ASK if status==BAD and t.get('verified') is not True else status


def orientation(t,r,c):
    if t.get('reference') not in ('rows','cols'):
        return False
    sc=t.get('scores',{})
    if not all(k in sc for k in ('PA','UA')):
        return False
    pairs=0
    for i,row in enumerate(t['cells']):
        if not r[i] or not c[i] or None in (sc['PA'][i],sc['UA'][i]):
            continue
        den=(r[i],c[i]) if t['reference']=='rows' else (c[i],r[i])
        x,y=[D(row[i])*100/v for v in den]
        a,b=[number(sc[k][i]) for k in ('PA','UA')]
        if BAD in (compare_value(x,b),compare_value(y,a)):
            return False
        if BAD in (compare_value(x,a),compare_value(y,b)):
            pairs+=1
    return pairs>0


def extra(case):
    for t in case.get('partial',[]):
        tp=t['tp']
        if type(tp)!=int or tp<0:
            raise ValueError('tp 必须是非负整数')
        for metric,key in [('PA','reference'),('UA','predicted')]:
            if metric not in t:
                continue
            n=t.get(key)
            if type(n)!=int or n<=0 or n<tp:
                yield t,'M05',ASK,f'{metric} 缺有效分母或计数不合法'
                continue
            x=D(tp)*100/n
            yield t,'M05',compare_value(x,number(t[metric])),f"{metric} 原报 {t[metric]}%，{tp}/{n} = {x:.5f}%"
    for t in case.get('repeats',[]):
        a,b=number(t['a']),number(t['b'])
        if unit(b)>unit(a):
            a,b=b,a
        state=compare_value(b,a,unit(b)/2)
        yield t,'C01',state,f"{t['metric']} 跨章节 {t['a']} 与 {t['b']}，差 {abs(a-b)}，仅核显示值"
    for t in case.get('regressions',[]):
        v={k:number(t[k]) for k in ('rmse','mae','bias','r2','sse','sst') if k in t}
        if t.get('comparable') is False:
            yield t,'R01',ASK,'验证样本、权重或单位不同'
            continue
        if 'rmse' in v and len(v.keys() & {'mae','bias','r2'})>0:
            x=v['rmse']
            for k in ['mae','bias']:
                if k in v:
                    y=v[k]
                    bad=(x<0 or (k=='mae' and y<0) or abs(y)>x+(unit(x)+unit(y))/2)
                    constraint='0 ≤ MAE ≤ RMSE' if k=='mae' else '|bias| ≤ RMSE'
                    yield t,'R01',BAD if bad else OK,f"RMSE {x}，{k.upper()} {y}，核对 {constraint}"
            if 'r2' in v:
                y=v['r2']
                bad=x<0 or y>1 or (t.get('r2_kind')=='corr_squared' and y<0)
                yield t,'R02',BAD if bad else OK,f'RMSE {x}、R² {y} 仅核非负误差与 R² 取值范围，未复现模型'
        if {'sse','sst','r2'}<=v.keys():
            a,b=v['sse'],v['sst']
            if b<=unit(b)/2 or a<0:
                yield t,'R03',ASK,'SST 不稳定或 SSE 无效'
                continue
            x=1-a/b
            err=(unit(a)+a/b*unit(b))/(2*b-unit(b))
            yield t,'R03',compare_value(x,v['r2'],err),f"1−SSE/SST = {x:.6f}，原报 R² {v['r2']}"
    for t in case.get('areas',[]):
        if t.get('comparable') is False:
            yield t,'A01',ASK,'区域、单位或时段不一致'
            continue
        if 'parts' in t:
            parts=list(map(number,t['parts']))
            if len(parts)<2 or min(parts)<0:
                raise ValueError('需要至少两个非负面积')
            total=number(t['total'])
            yield t,'A02',compare_value(sum(parts),total,sum(map(unit,parts))/2),f'分项和 {sum(parts)}，原报 {total}'
        if 'before' in t:
            a,b=number(t['before']),number(t['after'])
            if min(a,b)<0:
                raise ValueError('起止面积不可为负')
            diff=b-a
            for k in ('delta','rate'):
                if k not in t:
                    continue
                reported=number(t[k])
                if k=='rate':
                    if a<=unit(a)/2:
                        yield t,'A01',ASK,'起始面积接近 0'
                        continue
                    x=100*diff/a
                    err=100*(unit(b)+b/a*unit(a))/(2*a-unit(a))
                else:
                    x,err=diff,(unit(a)+unit(b))/2
                yield t,'A01',compare_value(x,reported,err),f'{a} → {b}，{k} 复算 {x:.5f}，原报 {reported}'
        if 'transition' in t:
            grid=[list(map(number,row)) for row in t['transition']]
            if not grid or not grid[0] or any(len(row)!=len(grid[0]) or min(row)<0 for row in grid):
                raise ValueError('面积转移表必须是非负矩形')
            for k,lines in [('rows',grid),('cols',list(zip(*grid)))]:
                if k not in t:
                    continue
                if len(t[k])!=len(lines):
                    raise ValueError('边际数量不符')
                for i,(row,y) in enumerate(zip(lines,t[k]),1):
                    yield t,'A03',compare_value(sum(row),number(y),sum(map(unit,row))/2),f'{k}[{i}] 面积合计 {sum(row)}，原报 {y}'


def route(text):
    patterns={'分类':r'混淆矩阵|总体精度|分类|classification|confusionmatrix|overallaccuracy',
              '回归':r'反演|回归|生物量|rmse|regression|biomass|meansquarederror',
              '变化':r'面积变化|转移矩阵|演变|变化检测|areachange|changedetection|transitionmatrix|dynamics',
              '综述':r'综述|研究进展|systematicreview|bibliometric'}
    return [k for k,p in patterns.items() if re.search(p,text,re.I)]
