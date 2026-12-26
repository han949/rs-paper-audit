"""Synthetic conditions only. None of these tests labels a paper or author."""
from decimal import Decimal as D
from itertools import combinations_with_replacement
import json
from math import comb
from pathlib import Path
import random
import struct
import sys
import tempfile
import unittest

import pymupdf
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'skills/rs-paper-audit/scripts'))
from audit import audit, inspect
from fulltext import origin_candidates
from origins import ASK, EDGE, FIT, LEAD, CONFLICT, QUIET, spearman, sign_tail, load_table
from random_formulas import write_workbook
from screen import screen


def item(kind='accuracy', **fields):
    return dict(kind=kind, location='p3 Table 2', metric='synthetic', verified=True,
                evidence='p2 Methods', **fields)


def results(*items, **extra):
    rows = audit(dict(origin_checks=list(items), **extra))
    return [r for r in rows if r['rule'].startswith('N')]


def state(t):
    return results(t)[0]['status']


def matched(n=10, seed=77):
    rng = random.Random(seed)
    blocks = []
    for i in range(n):
        ids = [str(i*10+j) for j in range(10)]
        blocks.append(dict(id=str(i), target=list(map(list, zip(ids, rng.sample(ids, 10)))),
                           control=[[x, x] for x in ids]))
    return item('association', basis='matched_blocks', direction='positive', independent=True,
                quality=dict(matched=True, target='protocol A', control='protocol A'),
                exchangeable=True, prespecified=True, reference='synthetic control', blocks=blocks)


class Feasibility(unittest.TestCase):
    def test_count_interval(self):
        row = item(n=37, basis='counts', value='93.40')
        self.assertEqual(state(row), CONFLICT)
        self.assertEqual(state(dict(row, value='94.59')), FIT)
        self.assertEqual(state(dict(row, n=3, value='66.66')), EDGE)
        self.assertEqual(state(dict(row, n=32, value='3.12')), FIT)  # 3.125, ties accepted
        self.assertEqual(state(dict(row, n=32, value='3.13')), FIT)
        self.assertEqual(state(dict(row, n=100000)), ASK)
        self.assertEqual(state(dict(row, value='101.00')), CONFLICT)

    def test_exclusions(self):
        row = item(n=37, basis='counts', value='93.40')
        for patch in [dict(verified=False), dict(basis='weighted'), dict(basis='cv'),
                      dict(n=True), dict(n=0), dict(n=None), dict(evidence=''), dict(approximate=True),
                      dict(location=None), dict(comparable=False)]:
            self.assertEqual(state(row | patch), ASK)
        with self.assertRaises(ValueError):
            state(dict(row, value=93.40))
        self.assertFalse(results())

    def test_sd_constraints(self):
        row = item('mean', basis='unweighted_discrete', step='1', offset='0',
                   n=3, value='2.33', sd='0.41', sd_kind='sample')
        self.assertEqual([r['status'] for r in results(row)], [FIT, CONFLICT])
        proof = results(row)[1]['evidence']
        self.assertEqual((proof['minimum_q'],proof['first_candidate']),(17,17))
        self.assertEqual(proof['candidate_sums'], [7,7])
        self.assertEqual(results(dict(row, sd='0.58'))[1]['status'], FIT)
        self.assertEqual(results(dict(row, sd='0.47', sd_kind='population'))[1]['status'], FIT)
        self.assertEqual(results(dict(row, sd_kind='se'))[1]['status'], ASK)
        self.assertEqual(results(dict(row, n=4, value='1.00', sd='1.00'))[1]['status'], CONFLICT)
        self.assertEqual(results(dict(row, value='2.30'))[1]['status'], ASK)
        self.assertEqual(state(dict(row, basis='area_weighted')), ASK)

    def test_small_exhaustive_feasible_summaries(self):
        for n in range(2, 7):
            for codes in combinations_with_replacement(range(-2, 3), n):
                x = [D(i)/4-D('0.1') for i in codes]
                mean = sum(x)/n
                ss = sum((v-mean)**2 for v in x)
                for kind, divisor in [('population', n), ('sample', n-1)]:
                    t = item('mean', basis='unweighted_discrete', step='0.25', offset='-0.1',
                             n=n, value=f'{mean:.3f}', sd=f'{(ss/divisor).sqrt():.3f}', sd_kind=kind)
                    self.assertEqual([r['status'] for r in results(t)], [FIT, FIT], (codes, t))

    def test_native_levels(self):
        t = item('grid', basis='native_readings', step='0.0000275', offset='-0.2',
                 values=['0.3125725', '0.3125760', None, '0.313'])
        self.assertEqual(results(t)[0]['evidence']['counts'], {FIT:1, CONFLICT:1, EDGE:0, ASK:2})
        self.assertEqual(state(dict(t, tolerance='0.000004')), ASK)
        self.assertEqual(state(dict(t, tolerance='0.000004', values=t['values'][:2])), FIT)
        self.assertEqual(state(dict(t, basis='bilinear')), ASK)
        self.assertEqual(state(dict(t, values=['0.123'])), ASK)
        self.assertEqual(state(dict(t, values=['0.3125724'])), EDGE)
        self.assertEqual(state(dict(t, values=['0.3125'], step='0.0000', verified=False)), ASK)
        with self.assertRaises(ValueError):
            state(dict(t, step='0'))

    def test_same_pixel(self):
        t = item('ndvi', basis='same_pixel', rows=[['0.1000','0.4000','0.6000'],
                ['0.1000','0.4000','0.2000'], ['0.0','0.0','0.1'], [None,'0.31','0.25']])
        self.assertEqual(results(t)[0]['evidence']['counts'], {FIT:1, CONFLICT:1, ASK:2, EDGE:0})
        self.assertEqual(state(dict(t, basis='regional_mean')), ASK)
        self.assertEqual(state(dict(t, rows=[['-0.200','0.400','3.000']])), FIT)

    def test_binary_export(self):
        def fp(x):
            return struct.unpack('f',struct.pack('f',x))[0]
        codes = range(10000, 20000, 10)
        single = [fp(fp(k*fp(.0000275))+fp(-.2)) for k in codes]
        double = [k*.0000275-.2 for k in codes]
        for seq in (single, double):
            grid = item('grid', basis='native_readings', step='0.0000275', offset='-0.2',
                        values=list(map(str,seq)))
            self.assertEqual(results(grid)[0]['evidence']['counts'][CONFLICT], 0)
        rows = [[str(x), str(y), str(fp(fp(y-x)/fp(y+x)))] for x, y in zip(single, single[::-1])]
        ndvi = item('ndvi', basis='same_pixel', rows=rows)
        self.assertEqual(results(ndvi)[0]['evidence']['counts'][CONFLICT], 0)
        self.assertNotEqual(state(item(n=3,basis='counts',value=str(fp(100/3)))),CONFLICT)


class Association(unittest.TestCase):
    def test_math(self):
        self.assertAlmostEqual(spearman([(0,0),(0,1),(1,2)]), 3**0.5/2)
        self.assertIsNone(spearman([(0,0),(0,1)]))
        for n in range(1, 21):
            for k in range(n+1):
                self.assertEqual(sign_tail(k, n), sum(comb(n,i) for i in range(k, n+1))/2**n)

    def test_independent_column(self):
        t = matched()
        r, = results(t)
        self.assertEqual(r['status'], LEAD)
        self.assertEqual(r['evidence']['p'], 1/1024)
        self.assertEqual(results(t, association_tests=11)[0]['status'], QUIET)
        self.assertEqual([x['status'] for x in results(*[t]*11)], [QUIET]*11)
        with self.assertRaises(ValueError):
            results(t, t, association_tests=1)

    def test_no_posthoc_or_invalid_controls(self):
        t = matched()
        for k in ('prespecified', 'independent', 'exchangeable', 'reference'):
            self.assertEqual(state(t | {k: False}), ASK)
        for q in (None, {'matched':True}, dict(target='noisy',control='clear',matched=False)):
            self.assertEqual(state(dict(t, quality=q)), ASK)
        self.assertEqual(state(matched(7)), ASK)
        self.assertEqual(state(dict(t, direction='negative')), ASK)
        for v in ([], [['1','1']]*10, t['blocks'][1]['target'][::-1], [['1',None]]*10):
            t['blocks'][0]['target'] = v
            self.assertEqual(state(t), ASK)

    def test_negative_association_and_ties(self):
        t = matched()
        t['direction'] = 'negative'
        for i, b in enumerate(t['blocks']):
            b['control'] = [[x, str(-int(y))] for x,y in b['control']]
            if i in (0, 1):
                b['target'] = [[x, str(int(y)-1)] for x,y in b['control']]
        r, = results(t)
        self.assertEqual(r['evidence']['informative'], 8)
        self.assertEqual(r['status'], LEAD)

    def test_balanced_differences(self):
        t = matched()
        for b in t['blocks'][::2]:
            b['target'], b['control'] = b['control'], b['target']
        self.assertEqual(state(t), QUIET)


class InputRoutes(unittest.TestCase):
    def test_csv_select_only_needed_fields(self):
        with tempfile.TemporaryDirectory() as root:
            p = Path(root)/'samples.csv'
            p.write_text('red,nir,v,unused\n0.1000,0.4000,0.6000,private\n0.0100,,0.5,x\n',encoding='utf-8-sig')
            plan = dict(origin_checks=[item('ndvi', basis='same_pixel', columns=['red','nir','v']),
                                       item('grid', basis='native_readings', columns=['red'], step='0.01',offset='0')])
            case = load_table(plan,p)
            self.assertNotIn('private',json.dumps(case))
            t, g = case['origin_checks']
            self.assertEqual(g['values'],['0.1000','0.0100'])
            self.assertEqual(t['rows'][1][1],None)
            self.assertEqual(state(t), ASK)
            self.assertEqual(state(g), FIT)
            self.assertEqual(t['table_sha256'],g['table_sha256'])

    def test_csv_matched_blocks(self):
        with tempfile.TemporaryDirectory() as root:
            t = matched()
            lines = ['site,x,y,cx,cy']
            for b in t.pop('blocks'):
                for target, control in zip(b['target'],b['control']):
                    lines.append(','.join([b['id']]+target+control))
            p = Path(root)/'samples.csv'
            p.write_text('\n'.join(lines),encoding='utf8')
            t['columns'] = lines[0].split(',')
            plan = load_table(dict(origin_checks=[t]),p)
            self.assertEqual(state(plan['origin_checks'][0]), LEAD)

    def test_csv_no_ambiguous_selection(self):
        with tempfile.TemporaryDirectory() as root:
            p = Path(root)/'test.csv'
            for data in ('v,v\n1,2', 'v\n=RAND()', 'v,w\n0.0002', 'wrong\n0.1'):
                p.write_text(data,encoding='utf8')
                with self.assertRaises(ValueError):
                    load_table(dict(origin_checks=[item('grid',columns=['v'])]),p)

    def test_candidates_are_not_findings(self):
        self.assertFalse(list(origin_candidates('We trained a random forest on random subsets.')))
        hits = list(origin_candidates('n=37.  1.20 ± 0.01. NDVI.  np.random.uniform(0,1)'))
        self.assertEqual({h['rule'] for h in hits}, {'N01','N02','N04','N06'})
        self.assertTrue(all(h['verified'] is False for h in hits))

    def test_workbook(self):
        try:
            from openpyxl import Workbook
        except ImportError:
            self.skipTest('XLSX support optional')
        with tempfile.TemporaryDirectory() as root:
            path = Path(root)/'synthetic.xlsx'
            doc = Workbook()
            sheet = doc.create_sheet('observations')
            sheet.sheet_state = 'hidden'
            for i, value in enumerate(['=ROUND(RAND(),3)', '=randbetween(0,8)', '=_xlfn.RANDARRAY(3,2)',
                                       '="RAND()"', '=MYRAND()', 'RAND()', '=RAND()+RAND()', '0.69']):
                sheet.cell(i+1, 3).value = value
            doc.save(path)
            before = path.read_bytes()
            write_workbook(path, path.parent)
            r = json.loads((path.parent/'formulas.json').read_text(encoding='utf8'))
            self.assertEqual(r['formula_cells'], 6)
            self.assertEqual(r['matched_cells'], 4)
            self.assertEqual(r['groups'][0]['examples'], ['C1','C7'])
            self.assertEqual(path.read_bytes(), before)

    def test_batch_scope(self):
        with tempfile.TemporaryDirectory() as root:
            out, queue = Path(root), []
            for j in range(3):
                d = out/str(j)
                d.mkdir()
                path = d/'synthetic.pdf'
                with pymupdf.open() as doc:
                    doc.new_page().insert_text((72, 72), f'Test {j}. n=37 validation samples. OA 93.40%')
                    doc.save(path)
                index = inspect(path, d)
                self.assertTrue(json.loads((d/'numbers.json').read_text(encoding='utf8'))['origin_candidates'])
                (d/'index.json').write_text(json.dumps(index),encoding='utf8')
                case = dict(sha256=index['sha256'],origin_checks=[matched(8),item(n=37,basis='counts',value='93.40')])
                (d/'case.json').write_text(json.dumps(case),encoding='utf8')
                queue.append(dict(folder=str(j),file=path,title='synthetic',sha256=index['sha256']))
            screen(out,queue)
            info = json.loads((d/'findings.json').read_text(encoding='utf8'))
            r, a = [x for x in info['findings'] if x['rule'].startswith('N')]
            self.assertEqual(r['evidence']['p_adjusted'], 3/256)
            self.assertEqual(r['status'], QUIET)
            self.assertEqual(a['status'], CONFLICT)
