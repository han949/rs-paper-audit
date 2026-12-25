import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'skills/rs-paper-audit/scripts'))
import library
from samples import summarize
import pymupdf

class LibraryTests(unittest.TestCase):
    def test_pagination(self):
        pages=[dict(results=[1],meta={'next_cursor':'next'}),dict(results=[2],meta={'next_cursor':None})]
        with patch.object(library,'api',side_effect=pages):
            self.assertEqual(list(library.works('A20')),[1,2])

    def test_open_only(self):
        w={'locations':[dict(is_oa=False,pdf_url='https://example.org/closed'),dict(is_oa=True,pdf_url='https://example.org/open')]}
        self.assertEqual(library.urls(w),['https://example.org/open'])
        for bad in ('file:///etc/hosts','https://127.0.0.1/','https://[::1]/','http://example.org/'):
            with self.assertRaises(ValueError):
                library.public(bad)

    def test_multiple_authors(self):
        work=dict(authorships=[{'author':dict(id='A1',display_name='A')},{'author':dict(id='A2',display_name='B')}])
        with tempfile.TemporaryDirectory() as path,patch.object(library,'api',return_value=work):
            args=library.argparse.Namespace(name=None,author=None,paper='W1',by=None,single=False)
            self.assertEqual(library.resolve(args,Path(path)),(None,[]))
            args.by='A2'
            self.assertEqual(library.resolve(args,Path(path))[0],'A2')

    def test_local(self):
        with tempfile.TemporaryDirectory() as root,patch.object(library,'api',side_effect=AssertionError):
            p=Path(root)/'sample.pdf'
            with pymupdf.open() as doc:
                doc.new_page().insert_text((55,70),'A synthetic test of classification accuracy')
                doc.save(p)
            out=Path(root)/'out'
            with patch.object(sys,'argv',['library',str(out),'--pdf',str(p)]):
                library.main()
            q=json.loads((out/'queue.json').read_text(encoding='utf8'))
            self.assertEqual(len(q),1)
            self.assertTrue((out/q[0]['folder']/'triage.json').exists())

    def test_shared(self):
        r=summarize([dict(split='train',lat='5',lon='100',site_id='abc'),
                     dict(split='test',lat='5.00',lon='100',site_id='b')])
        d=r['comparison']['train vs test']
        self.assertEqual(d['coords']['shared'],1)
        self.assertEqual(d['site_id']['shared'],0)
        self.assertIsNone(d['tile_id']['shared'])
