"""Render the API's actual least-privilege policy for existing guarded instances."""
import subprocess
import unittest
import yaml


class ReadOnlyAPI(unittest.TestCase):
    def render(self, readonly):
        result = subprocess.run(['helm', 'template', 'compat', 'charts/fabric-api', '--namespace', 'legacy-fabric',
            '--set', 'image.digest=sha256:'+'a'*64, '--set', 'auth.existingSecret=existing-api-auth',
            '--set', 'tls.existingSecret=existing-api-tls', '--set', 'access.readOnly='+str(readonly).lower()],
            capture_output=True, text=True, check=True)
        return list(yaml.safe_load_all(result.stdout))

    def test_readonly_removes_write_and_keeps_existing_runtime_outside_release(self):
        for readonly in [True, False]:
            docs = self.render(readonly)
            role = next(d for d in docs if d['kind'] == 'ClusterRole')
            self.assertEqual(role['rules'][0]['verbs'], ['get'] if readonly else ['get', 'patch'])
            self.assertEqual(role['rules'][0]['resourceNames'], ['advanced-fabric'])
            deployment = next(d for d in docs if d['kind'] == 'Deployment')
            env = {v['name']:v.get('value')for v in deployment['spec']['template']['spec']['containers'][0]['env']}
            self.assertEqual(env['PRODUCT_READ_ONLY'], str(readonly).lower())
            self.assertNotIn('AdvancedFabric', [d['kind']for d in docs])
            self.assertNotIn('CustomResourceDefinition', [d['kind']for d in docs])
            self.assertNotIn('DaemonSet', [d['kind']for d in docs])
