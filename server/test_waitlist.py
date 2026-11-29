import concurrent.futures, tempfile, unittest
from pathlib import Path
import waitlist as w
class Tests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory(); w.DB=Path(self.temp.name)/'test.db'
        self.data=dict(name='Тест',email='Reader@example.ru',consent=True,autograph=True)
    def tearDown(self): self.temp.cleanup()
    def test_concurrent_duplicate(self):
        w.save(self.data)
        with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool: list(pool.map(w.save,[self.data]*12))
        w.save(dict(self.data,email='READER@EXAMPLE.RU',name='Другой'))
        with w.connect() as db: rows=db.execute('SELECT name,autograph,consent_version FROM applications').fetchall()
        self.assertEqual(rows,[('Тест',1,'2026-11-23-v1')])
    def test_validation(self):
        for change in [dict(consent=False),dict(email='bad'),dict(name=''),dict(website='spam'),dict(phone='x'*41)]:
            with self.assertRaises(ValueError): w.save(dict(self.data,**change))
    def test_csv(self):
        w.save(dict(self.data,name='=DANGEROUS()',phone='+79990000000'))
        result=w.export_csv().decode('utf-8-sig')
        self.assertIn("'=DANGEROUS()",result); self.assertIn("'+79990000000",result)
