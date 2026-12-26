"""Conditional checks on reported measurements. Never infer how a value was created."""
from fractions import Fraction as F
from math import ceil, floor, sqrt
from statistics import median

if __package__:
    from .checks import ASK, EDGE, number, unit
else:
    from checks import ASK, EDGE, number, unit

FIT, CONFLICT = '必要条件相容', '数值不相容'
LEAD, QUIET = '统计线索', '未触发预设条件'
RULES = {
    'accuracy': ('N01', 'counts'),
    'mean': ('N01', 'unweighted_discrete'),
    'grid': ('N03', 'native_readings'),
    'ndvi': ('N04', 'same_pixel'),
    'association': ('N05', 'matched_blocks'),
}


def display(s):
    x = number(s)
    return F(x), F(unit(x))


def float_margin(*magnitudes):
    """Conservative review band for a few rounded binary32 operations, not a fit criterion."""
    return F(4, 2**24 - 4) * sum(map(abs, magnitudes))


def result(t, rule, status, text, **evidence):
    return dict(rule=rule, status=status, location=t.get('location') or '—',
                detail=f"{t.get('metric') or t.get('kind')} · {text}", evidence=evidence)


def lattice(t):
    step, offset = F(number(t['step'])), F(number(t['offset']))
    if step <= 0:
        raise ValueError('原始测量步长须为正')
    return step, offset


def sums(x, width, n, step, offset, bounded=False):
    lo = ceil((x - width - offset) * n / step)
    hi = floor((x + width - offset) * n / step)
    return (max(0, lo), min(n, hi)) if bounded else (lo, hi)


def square_bounds(s, n, step, sd, width, divisor):
    """For integer codes S=sum(k), Q=sum(k²), Q≡S mod 2."""
    k, r = divmod(s, n)
    # Minimum Q at fixed S occurs when the codes differ by at most one.
    min_q = (n - r) * k*k + r * (k+1)**2
    low = F(s*s, n) + divisor * (max(0, sd - width) / step) ** 2
    high = F(s*s, n) + divisor * ((sd + width) / step) ** 2
    start = max(min_q, ceil(low))
    return low, high, min_q, start + (s - start) % 2


def sd_possible(lo, hi, n, step, sd, width, divisor):
    for s in range(lo, hi + 1):
        _, high, _, first = square_bounds(s, n, step, sd, width, divisor)
        if first <= high:
            return True
    return False


def summary(t):
    n = t.get('n')
    accuracy = t['kind'] == 'accuracy'
    if type(n) is not int or n < 1 or t.get('value') is None:
        yield result(t, 'N01', ASK, '需要同一组有效样本数和报告值。')
        return
    if not accuracy and not {'step', 'offset'} <= t.keys():
        yield result(t, 'N01', ASK, '缺原始测量步长或零点，不能从印刷小数位猜测。')
        return
    step, offset = (F(100), F(0)) if accuracy else lattice(t)
    x, q = display(t['value'])
    lo, hi = sums(x, q/2, n, step, offset, accuracy)
    a, b = sums(x, q, n, step, offset, accuracy)
    wide_lo, wide_hi = sums(x, q + float_margin(x-offset, offset), n, step, offset, accuracy)
    label = '正确数' if accuracy else '原始编码和'
    info = f"n={n}，原报 {t['value']}{'%' if accuracy else ''}，可取值 {offset} + {step} × 整数/{n}。"
    if lo > hi:
        k = floor((x - offset) * n / step)
        ks = sorted({max(0, min(n, i)) if accuracy else i for i in (k, k+1)})
        near = [f'{i} → {float(offset+step*i/n):.10g}' for i in ks]
        status = EDGE if a <= b else ASK if wide_lo <= wide_hi else CONFLICT
        info += f"常规舍入无解，邻近{label}及结果为 {', '.join(near)}。核实浮点精度、分母、截断、加权与跨折汇总。"
    elif q*n >= step and (not accuracy or 0 <= x <= 100):
        status = ASK
        info += '显示步长不小于相邻可取值间距，单项筛查分辨力不足。'
    else:
        status = FIT
        info += f'{label}可取 {lo} 至 {hi}。'
    yield result(t, 'N01', status, info, n=n, compatible_codes=[lo, hi] if lo <= hi else None)
    if accuracy or 'sd' not in t:
        return
    if t.get('sd_kind') not in ('sample', 'population') or n < 2 or lo > hi or b-a > 5000:
        yield result(t, 'N02', ASK, '需确认标准差定义和至少两个观测，均值可行且候选编码和范围可枚举。')
        return
    sd, u = display(t['sd'])
    if sd < 0:
        raise ValueError('标准差不可为负，检查表头和符号')
    divisor = n - int(t['sd_kind'] == 'sample')
    if sd_possible(lo, hi, n, step, sd, u/2, divisor):
        status = FIT
    elif sd_possible(a, b, n, step, sd, u, divisor):
        status = EDGE
    elif (wide_hi-wide_lo > 5000 or
          sd_possible(wide_lo, wide_hi, n, step, sd, u+float_margin(sd), divisor)):
        status = ASK
    else:
        status = CONFLICT
    text = f"均值 {t['value']}，SD {t['sd']}，方差分母 {divisor}。"
    evidence = dict(divisor=divisor, candidate_sums=[lo, hi])
    if lo == hi:
        low, high, min_q, first = square_bounds(lo, n, step, sd, u/2, divisor)
        text += (f'编码和 S={lo}，按常规舍入反推编码平方和 Q 约在 [{float(low):.10g}, {float(high):.10g}]。'
                 f'Q 至少为 {min_q} 且须与 S 同奇偶，从区间下界起首个满足条件的整数为 {first}。')
        evidence.update(q_interval=[str(low),str(high)], minimum_q=min_q, first_candidate=first)
    else:
        text += f'逐一核对 {lo} 至 {hi} 共 {hi-lo+1} 个候选编码和。'
    text += '下界和奇偶性相容也不保证存在原样本。核实 SD、SE、误差线、浮点精度及中间舍入。'
    yield result(t, 'N02', status, text, **evidence)


def grid_value(s, step, offset, tolerance):
    x, q = display(s)
    if q + 2*tolerance >= step:
        return ASK, '精度不足以分辨原始步长'
    code = round((x - offset) / step)
    closest = offset + code * step
    error = abs(x - closest)
    margin = float_margin(step * code, offset)
    if (q + 2*(tolerance+margin) >= step or
            q+tolerance < error <= q+tolerance+margin):
        return ASK, '需核对浮点导出精度'
    state = FIT if error <= q/2+tolerance else EDGE if error <= q+tolerance else CONFLICT
    return state, f'原报 {s}，最近编码 {code} 对应 {float(closest):.12g}'


def ndvi_value(row):
    if not isinstance(row, list) or len(row) != 3:
        raise ValueError('每行按红光、近红外、NDVI 录入三个值')
    if None in row:
        return ASK, '缺少同像元观测'
    (r, dr), (n, dn), (v, dv) = map(display, row)
    for scale, state in ((F(1, 2), FIT), (F(1), EDGE), (F(1), ASK)):
        er, en, ev = dr*scale, dn*scale, dv*scale
        if state == ASK:
            # Unit-scale reflectances/NDVI. A near miss may be due to floating-point export.
            er += float_margin(max(1, abs(r)))
            en += float_margin(max(1, abs(n)))
            ev += float_margin(max(1, abs(v)))
        if abs(n+r) <= er+en:
            return ASK, '分母区间包含零，需核实掩膜和缩放'
        # The extrema of a linear-fractional function over this box are at corners.
        ratios = [(y-x)/(y+x) for x in (r-er, r+er) for y in (n-en, n+en)]
        lo, hi = min(ratios), max(ratios)
        if scale == F(1, 2):
            detail = f'原报 {row[2]}，按波段显示精度复算范围 [{float(lo):.8g}, {float(hi):.8g}]'
        if v+ev >= lo and v-ev <= hi:
            return state, detail
    return CONFLICT, detail


def readings(t, rule):
    grid = rule == 'N03'
    rows = t.get('values' if grid else 'rows')
    if not rows or (grid and not {'step', 'offset'} <= t.keys()):
        return result(t, rule, ASK, '缺观测值或原始量化参数。')
    if grid:
        step, offset = lattice(t)
        tolerance = F(number(t.get('tolerance', '0')))
        if tolerance < 0:
            raise ValueError('额外数值容差须非负')
        note = (f"按零点 {t['offset']}、步长 {t['step']}、额外容差 {t.get('tolerance','0')} 核对。"
                '核实浮点导出、重采样或平均。')
    else:
        note = '按 (近红外−红光)/(近红外+红光) 核对。检查缩放、浮点精度、配准、掩膜与先平均后计算。'
    counts = dict.fromkeys([CONFLICT, EDGE, FIT, ASK], 0)
    examples = []
    for i, row in enumerate(rows, 1):
        if row is None:
            status, why = ASK, '缺值'
        elif grid:
            status, why = grid_value(row, step, offset, tolerance)
        else:
            status, why = ndvi_value(row)
        counts[status] += 1
        if status in (CONFLICT, EDGE, ASK) and sum(e['status'] == status for e in examples) < 5:
            examples.append(dict(row=i, status=status, detail=why))
    status = next(s for s in (CONFLICT, EDGE, ASK, FIT) if counts[s])
    text = '，'.join(f'{s} {count}' for s, count in counts.items() if count) + '。' + note
    text += ' '.join(f"第{e['row']}项（{e['status']}）{e['detail']}。" for e in examples)
    return result(t, rule, status, text, counts=counts, examples=examples)


def ranks(seq):
    ordered = sorted(range(len(seq)), key=seq.__getitem__)
    ranks = [0] * len(seq)
    i = 0
    while i < len(seq):
        j = i+1
        while j < len(seq) and seq[ordered[i]] == seq[ordered[j]]:
            j += 1
        for k in ordered[i:j]:
            ranks[k] = i+j-len(seq)  # twice the centered average rank
        i = j
    return ranks


def spearman(rows):
    x, y = map(ranks, zip(*rows))
    den = sqrt(sum(i*i for i in x) * sum(i*i for i in y))
    if den:
        return round(sum(i*j for i, j in zip(x, y))/den, 12)


def sign_tail(k, n):
    # Exact one-sided probability for k or more weaker blocks out of n.
    term = total = 1
    for i in range(n-k):
        term = term * (n-i) // (i+1)
        total += term
    return F(total, 2**n)


def association(t, family):
    def skip(reason):
        return result(t, 'N05', ASK, reason)
    direction = t.get('direction')
    if (direction not in ('positive', 'negative') or not t.get('reference') or
            not all(t.get(k) is True for k in ('prespecified', 'independent', 'exchangeable'))):
        return skip('缺少预先指定的关联方向、同条件独立对照或区组内可交换性依据。')
    quality = t.get('quality') or {}
    if (quality.get('matched') is not True or
            not all(isinstance(quality.get(k), str) and quality[k].strip() for k in ('target', 'control'))):
        return skip('缺少两侧测量精度和噪声可比的证据。核对传感器、时间窗、空间尺度及质控记录。')
    blocks = t.get('blocks', [])
    if not 8 <= len(blocks) <= 10000:
        return skip('需要 8 至 10000 对独立区组，不能把相邻像元当作独立区组。')
    scores, seen, ids = [], set(), set()
    sign = 1 if direction == 'positive' else -1
    for i, b in enumerate(blocks, 1):
        if not b.get('id') or b['id'] in ids:
            return skip(f'第{i}对区组编号缺失或重复。')
        ids.add(b['id'])
        target, control = b.get('target', []), b.get('control', [])
        if len(target) < 8 or len(target) != len(control):
            return skip(f'第{i}对区组需两侧等量且各至少 8 对观测。')
        pair = []
        for rows in (target, control):
            if any(not isinstance(r, list) or len(r) != 2 or None in r for r in rows):
                return skip(f'第{i}对区组缺少完整的变量配对。')
            values = tuple(sorted((number(x), number(y)) for x, y in rows))
            if values in seen:
                return skip(f'第{i}对区组存在整块相同的观测，需检查重复使用。')
            seen.add(values)
            rho = spearman(values)
            if rho is None:
                return skip(f'第{i}对区组含常量，无法计算秩相关。')
            pair.append(rho)
        scores.append(dict(block=i, n=len(target), target=pair[0], control=pair[1]))
    changes = [sign*(s['control'] - s['target']) for s in scores]
    n = sum(d != 0 for d in changes)
    if n < 8:
        return skip(f'剔除并列后仅余 {n} 对独立区组，需至少 8 对。')
    k = sum(d > 0 for d in changes)
    p = sign_tail(k, n)
    adjusted = min(F(1), p * family)
    target, control = (median(s[key] for s in scores) for key in ('target', 'control'))
    if sign * control <= 0:
        return skip('对照组的中位秩相关不支持预设方向，不能据此评估关联减弱。')
    status = LEAD if adjusted <= F(1, 100) else QUIET
    def probability(v):
        return f'{float(v):.5g}' if float(v) else '<1e-300'
    detail = (f'Spearman ρ 中位数为待核组 {target:.4f}、对照组 {control:.4f}。'
              f'预设方向下 {k}/{n} 对区组关联较弱，另有 {len(blocks)-n} 对并列。'
              f'单侧符号检验 p {probability(p)}，Bonferroni 校正 {family} 项后 p {probability(adjusted)}。'
              '只检验关联减弱，核对错行、时相、空间尺度及观测噪声，不能推断随机数生成。')
    return result(t, 'N05', status, detail, weaker=k, informative=n, comparisons=family,
                  p=float(p) or None, p_adjusted=float(adjusted) or None, median_drop=median(changes), blocks=scores)


def check_origins(case):
    items = case.get('origin_checks', [])
    tests = sum(t.get('kind') == 'association' for t in items)
    family = case.get('association_tests', tests)
    if type(family) is not int or family < tests:
        raise ValueError('association_tests 不得小于本篇预设的关联检验数')
    for t in items:
        kind = t.get('kind')
        if kind not in RULES:
            raise ValueError('未知的数据来源检查类型')
        rule, basis = RULES[kind]
        if (not all(isinstance(t.get(k), str) and t[k].strip() for k in ('location','evidence'))
                or t.get('verified') is not True or
                t.get('basis') != basis or t.get('approximate') or t.get('comparable') is False):
            yield result(t, rule, ASK, '原页、来源或适用口径未确认。跳过，不计为阴性。')
        elif kind in ('accuracy', 'mean'):
            yield from summary(t)
        elif kind in ('grid', 'ndvi'):
            yield readings(t, rule)
        else:
            yield association(t, family)


def load_table(plan, path):
    """Select only explicitly named columns from one authorized UTF-8 CSV. Never evaluate cells."""
    import csv
    import hashlib
    import io

    columns = {'grid': 1, 'ndvi': 3, 'association': 5}
    items = [t for t in plan['origin_checks'] if 'columns' in t]
    if not items:
        raise ValueError('未指定需导入的列')
    raw = path.read_bytes()
    fingerprint = hashlib.sha256(raw).hexdigest()
    reader = csv.reader(io.StringIO(raw.decode('utf-8-sig'), newline=''), strict=True)
    header = next(reader, [])
    if not header or len(header) != len(set(header)):
        raise ValueError('需要唯一的 CSV 列名')
    selections = []
    for t in items:
        fields, kind = t['columns'], t['kind']
        if (not isinstance(fields, list) or columns.get(kind) != len(fields) or
                len(fields) != len(set(fields)) or not set(fields) <= set(header)):
            raise ValueError('检查类型、列数、重复列或表头不符')
        if any(k in t for k in ('values','rows','blocks')):
            raise ValueError('不可覆盖已有观测值')
        selections.append(([header.index(k) for k in fields], t, {}))
    for i, row in enumerate(reader, 1):
        if len(row) != len(header):
            raise ValueError(f'第 {i} 条记录长度不符，请检查缺失行或分隔符')
        for indices, t, blocks in selections:
            values = [row[j].strip() or None for j in indices]
            paired = t['kind'] == 'association'
            for value in (values[1:] if paired else values):
                if value is not None:
                    number(value)
            if paired:
                name = values[0]
                if not name:
                    raise ValueError(f'第 {i} 条记录缺少配对区组标识')
                b = blocks.setdefault(name, dict(id=name, target=[], control=[]))
                b['target'].append(values[1:3])
                b['control'].append(values[3:5])
            elif t['kind'] == 'grid':
                t.setdefault('values', []).append(values[0])
            else:
                t.setdefault('rows', []).append(values)
    for _, t, blocks in selections:
        t['source_columns'] = t.pop('columns')
        t['table_sha256'] = fingerprint
        if blocks:
            t['blocks'] = list(blocks.values())
    return plan


if __name__ == '__main__':
    import argparse
    import json
    from pathlib import Path

    parser = argparse.ArgumentParser(description='按 plan.json 指定的列从本地 CSV 生成核查输入')
    parser.add_argument('plan', type=Path)
    parser.add_argument('csv', type=Path)
    parser.add_argument('case', type=Path)
    args = parser.parse_args()
    data = load_table(json.loads(args.plan.read_text(encoding='utf-8-sig')), args.csv)
    with args.case.open('x', encoding='utf8') as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
