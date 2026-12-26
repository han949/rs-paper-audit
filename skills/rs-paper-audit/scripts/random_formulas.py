"""Read formula tokens only. No Excel process, calculation, macros or external links."""
from collections import Counter
from hashlib import sha256
import json
from zipfile import ZipFile


def functions(expression):
    from openpyxl.formula import Tokenizer
    found = set()
    for token in Tokenizer(expression).items:
        if token.type == 'FUNC' and token.subtype == 'OPEN':
            name = token.value[:-1].upper().lstrip('@').removeprefix('_XLFN.')
            if name in ('RAND', 'RANDBETWEEN', 'RANDARRAY'):
                found.add(name)
    return sorted(found)


def inspect_workbook(path):
    try:
        from openpyxl import load_workbook
        from openpyxl.formula.tokenizer import TokenizerError
        from openpyxl.utils import get_column_letter
    except ImportError as exc:
        raise RuntimeError('仅检查 XLSX 时需安装 openpyxl>=3.1') from exc
    if path.stat().st_size > 80 * 1024**2:
        raise ValueError('工作簿超过 80 MiB，未检查。')
    with ZipFile(path) as archive:
        if sum(item.file_size for item in archive.infolist()) > 256 * 1024**2:
            raise ValueError('工作簿解压后超过 256 MiB，未检查。')
    totals, sites, skipped = Counter(), {}, []
    formulas = hits = failed = cells = 0
    book = load_workbook(path, read_only=True, data_only=False, keep_links=False)
    try:
        for sheet in book.worksheets:
            sheet.reset_dimensions()
            for row in sheet.iter_rows():
                cells += max(1, len(row))
                if cells > 5_000_000:
                    raise ValueError('工作簿过大，未完成检查。请提供目标表的副本。')
                for cell in row:
                    if cell.data_type != 'f':
                        continue
                    formulas += 1
                    text = getattr(cell.value, 'text', cell.value)
                    try:
                        if not isinstance(text, str) or not text.startswith('='):
                            raise ValueError('unsupported formula')
                        names = functions(text)
                    except (TokenizerError, ValueError, IndexError):
                        failed += 1
                        if len(skipped) < 10:
                            skipped.append([sheet.title, cell.coordinate])
                        continue
                    hits += bool(names)
                    for name in names:
                        key = (sheet.title, get_column_letter(cell.column), name)
                        totals[key] += 1
                        if totals[key] <= 5:
                            sites.setdefault(key, []).append(cell.coordinate)
    finally:
        book.close()
    groups = [dict(sheet=k[0], column=k[1], function=k[2], cells=n, examples=sites[k])
              for k, n in totals.items()]
    return dict(rule='N06', sha256=sha256(path.read_bytes()).hexdigest(),
                formula_cells=formulas, matched_cells=hits, unparsed=failed,
                unparsed_examples=skipped, groups=groups,
                note='仅定位公式中的直接调用。先核用途、条件分支与论文引用列。抽样、模拟与不确定性分析可正常使用随机函数。'
                     '未查间接引用、命名公式、宏或粘贴为数值的结果。未检出不能排除随机生成。')


def write_workbook(path, folder):
    report = inspect_workbook(path)
    (folder/'formulas.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf8')
    lines = ['# 补充表中的随机函数', report['note'],
             '公式单元格 {formula_cells} 个，含直接调用 {matched_cells} 个，未能解析 {unparsed} 个。'.format(**report)]
    for g in report['groups']:
        lines.append('    {sheet} · {column} 列 · {function} · {cells} 个单元格 · '.format(**g)
                     + ', '.join(g['examples']))
    (folder/'formulas.md').write_text('\n\n'.join(lines)+'\n', encoding='utf8')
