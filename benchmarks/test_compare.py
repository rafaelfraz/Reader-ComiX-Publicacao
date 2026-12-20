import json
import sys
import tempfile
import unittest
from pathlib import Path
from zipfile import ZipFile
import subprocess


class HarnessTests(unittest.TestCase):
    def test_synthetic_comparison_success_and_failure(self):
        runner = Path(__file__).resolve().parent/'compare.py'
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            for v, count in [('a', 80), ('b', 40)]:
                folder = root/v
                folder.mkdir()
                (folder/'module.py').write_text('# comment\n'*count)
                with ZipFile(root/(v+'.zip'),'w') as z:
                    z.write(folder/'module.py','module.py')
            fixture = root/'a.zip'
            config = root/'config.json'
            command = [sys.executable, '-c', 'print(\'BENCH_METRICS {{"latency_ms": 2}}\')']
            config.write_text(json.dumps({'scenarios':[{'name':'demo','command':command}]}))
            cmd = [sys.executable,str(runner),'--baseline',str(root/'a'),'--candidate',str(root/'b'),
                   '--fixture',str(fixture),'--config',str(config),'--out',str(root/'report'),
                   '--baseline-artifact',str(root/'a.zip'),'--candidate-artifact',str(root/'b.zip'),
                   '--repeats','2','--warmups','0']
            result = subprocess.run(cmd, capture_output=True, text=True)
            self.assertEqual(result.returncode,0,result.stderr)
            report = json.loads((root/'report/report.json').read_text())
            self.assertEqual(len(report['scenarios']['demo']['baseline']['runs']),2)
            self.assertEqual(report['scenarios']['demo']['baseline']['stats']['latency_ms']['median'],2)
            self.assertEqual(report['versions']['candidate']['source']['lines'],40)
            self.assertIn('-50.0%', (root/'report/comparison.md').read_text())
            config.write_text(json.dumps({'scenarios':[{'name':'failure','command':[sys.executable,'-c','raise SystemExit(7)']}]}))
            result = subprocess.run(cmd, capture_output=True, text=True)
            self.assertEqual(result.returncode,1,result.stderr)
            self.assertIn('FAILED / not comparable',(root/'report/comparison.md').read_text())


if __name__ == '__main__':
    unittest.main()
