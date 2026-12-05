"""Render real customer chart boundaries rather than inspect template strings."""
import shutil
import subprocess
import unittest
from pathlib import Path
import yaml

CHART = Path(__file__).resolve().parents[1] / 'charts/re8ch-advanced-fabric'

@unittest.skipUnless(shutil.which('helm'), 'helm required')
class CustomerChartTests(unittest.TestCase):
    def render(self, *values, success=True):
        cmd=['helm','template','customer',str(CHART),'--namespace','customer-system']
        for value in values: cmd.extend(['--set',value])
        p=subprocess.run(cmd,capture_output=True,text=True)
        if not success:
            self.assertNotEqual(p.returncode,0)
            return []
        self.assertEqual(p.returncode,0,p.stderr)
        return [o for o in yaml.safe_load_all(p.stdout) if o]

    def test_dns_runs_without_fabric_or_cert_manager(self):
        docs=self.render('advancedFabric.dns.enabled=true','advancedFabric.dns.namespace=customer-system',
                         'advancedFabric.dns.certificate.create=false','advancedFabric.dns.singleNode=true',
                         'advancedFabric.dns.replicas=1','advancedFabric.dns.pdbMinAvailable=0')
        kinds=[d['kind'] for d in docs]
        self.assertIn('Deployment',kinds)
        self.assertNotIn('Certificate',kinds)
        self.assertNotIn('Issuer',kinds)
        self.assertNotIn('AdvancedFabric',kinds)
        self.assertTrue(all(d['metadata'].get('namespace','customer-system')=='customer-system' for d in docs))
        binding=next(d for d in docs if d['kind']=='ClusterRoleBinding')
        self.assertEqual(binding['subjects'][0]['namespace'],'customer-system')

    def test_ha_defaults_and_explicit_single_node(self):
        docs=self.render('advancedFabric.dns.enabled=true')
        self.assertIn('Certificate',[d['kind'] for d in docs])
        deployment=next(d for d in docs if d['kind']=='Deployment')
        self.assertGreaterEqual(deployment['spec']['replicas'],2)
        self.render('advancedFabric.dns.replicas=1',success=False)
        self.render('advancedFabric.dns.singleNode=true',success=False)

    def test_observers_can_be_disabled_without_changing_defaults(self):
        docs=self.render('advancedFabric.enabled=true','advancedFabric.serviceTrafficWindow.enabled=false',
                         'advancedFabric.nodeMeasurement.enabled=false','advancedFabric.networkQuality.enabled=false')
        agent=next(d for d in docs if d['kind']=='DaemonSet' and d['metadata']['name']=='advanced-fabric-agent')
        self.assertEqual([c['name'] for c in agent['spec']['template']['spec']['containers']],['agent','publisher'])
        docs=self.render('advancedFabric.enabled=true')
        agent=next(d for d in docs if d['kind']=='DaemonSet' and d['metadata']['name']=='advanced-fabric-agent')
        names=[c['name'] for c in agent['spec']['template']['spec']['containers']]
        self.assertIn('node-measurement',names)
        self.assertIn('service-traffic-window',names)
