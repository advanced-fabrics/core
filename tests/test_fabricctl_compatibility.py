import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


class FabricctlCompatibility(unittest.TestCase):
    def test_both_installed_entries_use_the_same_primary_version_and_help(self):
        with tempfile.TemporaryDirectory() as temporary:
            target = Path(temporary)
            for name in ('fabricctl', 'advfab'):
                (target/name).write_bytes((ROOT/'cli'/(name+'.py')).read_bytes())
            for name in ('fabricctl', 'advfab'):
                version = subprocess.run([sys.executable,str(target/name),'--version'],capture_output=True,text=True,check=True)
                self.assertEqual(version.stdout.strip(),'fabricctl 0.1.0-dev')
                helptext = subprocess.run([sys.executable,str(target/name),'--help'],capture_output=True,text=True,check=True)
                self.assertIn('usage: fabricctl',helptext.stdout)
                self.assertNotIn('route-set',helptext.stdout)

    def test_compatibility_alias_preserves_explicit_connection_and_proxy_arguments(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            for name in ('fabricctl', 'advfab'):
                (root/name).write_bytes((ROOT/'cli'/(name+'.py')).read_bytes())
            fake=root/'kubectl'
            fake.write_text('#!'+sys.executable+'\nimport json,sys\na=sys.argv[1:]\nprint(json.dumps({"metadata":{"uid":"owner"}}) if "kubernetes" in a else json.dumps({"arguments":a}))\n')
            fake.chmod(0o700)
            import os
            env={**os.environ,'PATH':str(root)+os.pathsep+os.environ['PATH']}
            args=['--kubeconfig','owner.yaml','--context','owner','--namespace','observability','subjects']
            outputs=[]
            for name in ('fabricctl','advfab'):
                out=subprocess.run([sys.executable,str(root/name),*args],capture_output=True,text=True,check=True,env=env)
                outputs.append(json.loads(out.stdout))
            self.assertEqual(outputs[0],outputs[1])
            self.assertEqual(outputs[0]['mode'],'observe-only')
            self.assertIn('--kubeconfig=owner.yaml',outputs[0]['observation']['arguments'])
            self.assertTrue(outputs[0]['observation']['arguments'][-1].endswith('/api/v1/subjects'))


if __name__=='__main__':unittest.main()
