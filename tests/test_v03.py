import sys,unittest,random
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'skills/rs-paper-audit/scripts'))
from audit import audit,OK,BAD,ASK,EDGE
from links import Links,sequences,coefficients,signature
from fulltext import normalize, ranges, range_pairs, share_candidates


def states(group,**data):
    record={'verified':True,'location':'p1','metric':'synthetic',**data}
    return [x['status'] for x in audit({group:[record]}) if x['status']!='未执行']


class Claims(unittest.TestCase):
    def test_range_index(self):
        items=[dict(location=str(i),**next(ranges(s))) for i,s in
               enumerate(['2–8 m','3–8 m','3–8 ha'])]
        self.assertEqual(list(range_pairs(items)),
                         [dict(indices=[0,1],different='lower',verified=False)])

    def test_share_prompt(self):
        prompt,=share_candidates('30 ha and 70 ha account for 60% of the total')
        self.assertFalse(prompt['verified'])
        self.assertEqual(list(map(float,prompt['trial_shares'])),[30,70])
        self.assertFalse(list(share_candidates('30 km2 and 70 ha account for 60% of the total')))

    def test_all_pairs(self):
        obs=[dict(location=str(i),value=x) for i,x in enumerate(['3.2','3.20','3.8'])]
        self.assertEqual(states('series',observations=obs),[OK,BAD,BAD])
        obs[-1]['split']='validation'
        self.assertEqual(states('series',observations=obs),[OK,ASK,ASK])

    def test_bounds(self):
        obs=[dict(location='p1',value=['15','35']),dict(location='p2',value=['10','35'])]
        self.assertEqual(states('series',observations=obs),[BAD,OK])
        obs[1]['approximate']=True
        self.assertEqual(states('series',observations=obs),[ASK,ASK])

    def test_denominator(self):
        args=dict(stable='300',gain='100',loss='100',numerator='gain',percent='20')
        self.assertEqual(states('shares',basis='initial',**args),[BAD])
        self.assertEqual(states('shares',basis='union',**args),[OK])
        self.assertEqual(states('shares',**args),[ASK])
        self.assertEqual(states('shares',part='1',whole='0',percent='0'),[ASK])

    def test_components(self):
        self.assertEqual(states('shares',parts=['80','10','10'],index=0,percent='90'),[BAD])
        self.assertEqual(states('balances',before='10.0',after='9.0',delta='-1.1'),[OK])
        self.assertEqual(states('balances',before='10.0',after='9.0',delta='-1.4'),[BAD])
        self.assertEqual(states('balances',parts=['40','50'],total='12',verified=False),[ASK])

    def test_chained(self):
        from decimal import Decimal as D,ROUND_DOWN
        a,b=17,31
        p=(D(100)*12/a).quantize(D('0.1'),rounding=ROUND_DOWN)
        u=(D(100)*12/b).quantize(D('0.1'),rounding=ROUND_DOWN)
        f=(2*p*u/(p+u)).quantize(D('0.1'),rounding=ROUND_DOWN)
        args=dict(cells=[[12,19],[5,23]],reference='cols',basis='counts')
        scores=dict(PA=[str(p),None],UA=[str(u),None],F1=[str(f),None])
        self.assertNotIn(BAD,states('matrices',scores=scores,**args))
        scores['F1'][0]='37'
        self.assertIn(BAD,states('matrices',scores=scores,**args))

    def test_typesetting(self):
        self.assertEqual(normalize('１２∙３ ha 11 560 ha'), '12.3 ha 11560 ha')
        self.assertEqual(normalize('0.222\u00a04'), '0.2224')


class Pairs(unittest.TestCase):
    def test_axis(self):
        self.assertFalse(list(sequences('0.1 0.2 0.3 0.4 0.5')))
        self.assertTrue(list(sequences('2.5 7.3 6.4 1.3 2.6')))

    def test_vector(self):
        v=list(coefficients('a1=0.231 7，a2=0.41, a3=0.123, a4=0.4'))
        self.assertEqual(v[0][0],('a',1,'0.2317'))
        self.assertFalse(list(coefficients('a1=1.0 a2=2.0 b3=4.0 b4=1.0')))

    def test_images(self):
        l=Links()
        gen=random.Random(32)
        a=bytes(gen.randrange(200) for _ in range(272))
        for doc,v in [('a',a),('b',bytes(x+17 for x in a)),('c',a[::-1])]:
            l.add_image((doc,1),1,signature(v))
        self.assertEqual([x['documents'] for x in l.result()['links']],[('a','b')])

    def test_text(self):
        l=Links()
        s=' '.join(f'term-{i}' for i in range(45))
        l.add_text('x',1,1,s)
        l.add_text('x',2,1,s)
        self.assertEqual(l.result()['links'],[])
        l.add_text('y',2,4,s.replace('term-10','sample'))
        self.assertIn('text',l.result()['links'][0]['signals'])

    def test_table(self):
        l=Links()
        for key,m in [('a',[[90,10],[6,50]]),('b',[[90,6],[10,50]])]:
            l.add_case(key,dict(matrices=[dict(cells=m,basis='counts',verified=True,location='p1')]))
        self.assertEqual(l.result()['links'][0]['signals'],['matrix'])
