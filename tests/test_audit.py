import sys
import unittest
import json
from pathlib import Path

skill = Path(__file__).resolve().parents[1]/'skills'/'rs-paper-audit'
sys.path.insert(0,str(skill/'scripts'))
from audit import audit, OK, BAD, ASK, RISK

def states(rule, **case):
    return [x['status'] for x in audit(case) if x['rule']==rule]

def matrix(**kw):
    return dict(location='p1',basis='counts',cells=[[3,1],[0,6]],verified=True) | kw

def scores(**kw):
    return states('M02',matrices=[matrix(**kw)])

class Rules(unittest.TestCase):
    def test_example(self):
        case=json.loads((skill/'references/example.json').read_text(encoding='utf8'))
        self.assertEqual([x['rule'] for x in audit(case) if x['status']==BAD],['D01','D02','M02'])
        self.assertEqual(states('V01',**case),[RISK])

    def test_partial(self):
        p=dict(location='p1',id='COPERNICUS/S2_SR_HARMONIZED',window=['2016-01-01','2019-12-31'])
        self.assertEqual(states('D01',products=[p]),[ASK])

    def test_level(self):
        p=dict(location='p1',id='COPERNICUS/S2',level='L2A')
        self.assertEqual(states('D04',products=[p]),[BAD])

    def test_edge(self):
        p=dict(location='p1',id='LANDSAT/LC09/C02/T1_L2',window=['2021-10-31']*2)
        self.assertEqual(states('D01',products=[p]),[OK])

    def test_direction(self):
        for ref,pa,ua in [('cols','100','75'),('rows','75','100')]:
            self.assertEqual(scores(reference=ref,scores=dict(PA=[pa,None],UA=[ua,None])),[OK,OK])
        self.assertEqual(scores(scores=dict(PA=['100',None])),[ASK])

    def test_percent(self):
        self.assertEqual(scores(basis='unknown',scores=dict(OA='32')),[])

    def test_broken(self):
        self.assertEqual(scores(rows=[4,7],scores=dict(OA='10')),[ASK])
        self.assertIn(BAD,states('M01',matrices=[matrix(rows=[4,7])]))

    def test_unverified(self):
        self.assertEqual(scores(verified=False,scores=dict(OA='10')),[ASK])

    def test_shape(self):
        for m in [[[1,2]], [[1,-1],[1,1]], [[1,2.5],[1,1]]]:
            with self.assertRaises(ValueError):
                scores(cells=m)

    def test_rounding(self):
        self.assertEqual(scores(cells=[[4,1],[0,1]],scores=dict(OA='83.3',Kappa='0.57')),[OK,OK])
        self.assertEqual(scores(cells=[[4,1],[0,1]],scores=dict(OA='83.30')),[BAD])

    def test_zero(self):
        self.assertEqual(scores(cells=[[0,0],[0,1]],scores=dict(Kappa='1',IoU=['0',None])),[ASK,ASK])

    def test_samples(self):
        self.assertEqual(states('M03',matrices=[matrix(sample_counts=[4,7],sample_location='p1')]),[ASK])

    def test_gain(self):
        t=dict(location='p5',metric='OA',before='50.00',after='60.00',verified=True)
        self.assertEqual(states('M04',changes=[dict(t,gain=g) for g in ['10','20','15']]),[OK,OK,BAD])
