from pathlib import Path
import sys,unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'skills/rs-paper-audit/scripts'))
from audit import audit, OK, BAD, ASK, EDGE, RISK
from checks import route

def check(group,**kw):
    t={'location':'p1','verified':True,**kw}
    return {f['rule']:f['status'] for f in audit({group:[t]}) if f['status']!='未执行'}

class Extended(unittest.TestCase):
    def test_rounding(self):
        for a,b in [('84.848','84.9'),('81.818','81')]:
            self.assertEqual(check('repeats',metric='PA',a=a,b=b)['C01'],EDGE)
        self.assertEqual(check('repeats',metric='PA',a='84.1',b='84.9')['C01'],BAD)

    def test_partial(self):
        self.assertEqual(check('partial',tp=4,reference=5,PA='80')['M05'],OK)
        self.assertEqual(check('partial',tp=4,reference=3,PA='80')['M05'],ASK)

    def test_axes(self):
        s=check('matrices',basis='counts',reference='cols',cells=[[4,1],[0,5]],scores={'PA':['80','100'],'UA':['100','83.3']})
        self.assertEqual(s['M06'],RISK)

    def test_regression(self):
        self.assertEqual(check('regressions',rmse='3.0',mae='4.0')['R01'],BAD)
        self.assertEqual(check('regressions',rmse='3.0',bias='-3.0')['R01'],OK)
        self.assertEqual(check('regressions',rmse='3',r2='-0.2')['R02'],OK)
        self.assertEqual(check('regressions',rmse='3',r2='-0.2',r2_kind='corr_squared')['R02'],BAD)
        self.assertEqual(check('regressions',sse='100',sst='200',r2='0.50')['R03'],OK)
        self.assertEqual(check('regressions',sse='100',sst='0',r2='0.50')['R03'],ASK)

    def test_area(self):
        self.assertEqual(check('areas',before='100',after='90',rate='-10')['A01'],OK)
        self.assertEqual(check('areas',before='0',after='90',rate='100')['A01'],ASK)
        self.assertEqual(check('areas',parts=['20','40'],total='71')['A02'],BAD)
        self.assertEqual(check('areas',transition=[['10','2'],['1','8']],cols=['11','16'])['A03'],BAD)
        self.assertEqual(check('areas',before='100',after='80',delta='-50',verified=False)['A01'],ASK)

    def test_route(self):
        self.assertEqual(route('分类与生物量反演变化检测'),['分类','回归','变化'])

    def test_end(self):
        self.assertEqual(check('products',id='LANDSAT/LT05/C02/T1_L2',window=['2020-02-02']*2)['D01'],BAD)
