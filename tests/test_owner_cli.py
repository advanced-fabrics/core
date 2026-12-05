import importlib.util
import json
from pathlib import Path
import types
import unittest
from unittest.mock import patch

spec = importlib.util.spec_from_file_location('advfab_cli', Path(__file__).resolve().parents[1] / 'cli/fabricctl.py')
cli = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cli)

class OwnerCLI(unittest.TestCase):
    def args(self, *args):
        return cli.parser().parse_args(['--kubeconfig','owner','--context','customer','--namespace','observability',*args])

    def setUp(self):
        self.calls=[]
        self.mode='observe-only'

    def kube(self, args, **kwargs):
        self.calls.append(args)
        if '--raw' in args:
            doc={'items': []}
        elif 'kubernetes' in args:
            doc={'metadata':{'uid':'cluster'}}
        else:
            doc={'metadata':{'uid':'instance','resourceVersion':'12'},'spec':{'mode':self.mode,'applyEnabled':False,'componentAPI':{'validitySeconds':180}}}
        if 'patch' in args:
            self.assertIn('--dry-run=server',args)
            p=json.loads(args[args.index('-p')+1])
            self.assertEqual(p['metadata'],{'uid':'instance','resourceVersion':'12'})
            self.assertEqual(p['spec'],{'componentAPI':{'validitySeconds':180}})
        return types.SimpleNamespace(returncode=0,stdout=json.dumps(doc),stderr='')

    def test_observation_api_uses_explicit_customer_service_proxy(self):
        with patch.object(cli.subprocess,'run',side_effect=self.kube):
            d=cli.run(self.args('snapshot','Service','web','--subject-namespace','apps'))
        self.assertEqual(d['clusterUID'],'cluster')
        self.assertEqual(self.calls[-1][-1],'/api/v1/namespaces/observability/services/advanced-fabric-observation-api:8080/proxy/api/v1/subjects/service/apps/web/snapshot')

    def test_validity_preview_is_uid_and_resource_version_fenced(self):
        with patch.object(cli.subprocess,'run',side_effect=self.kube):
            d=cli.run(self.args('validity','fabric','--seconds','180'))
        self.assertEqual(d['delivery'],'server-dry-run')

    def test_wrong_target_never_patches(self):
        with patch.object(cli.subprocess,'run',side_effect=self.kube), self.assertRaises(ValueError):
            cli.run(self.args('validity','fabric','--seconds','180','--expected-instance-uid','replacement'))
        self.assertFalse(any('patch' in a for a in self.calls))

    def test_guarded_apply_instance_not_editable(self):
        self.mode='guarded-apply'
        with patch.object(cli.subprocess,'run',side_effect=self.kube), self.assertRaises(ValueError):
            cli.run(self.args('validity','fabric','--seconds','180'))
        self.assertFalse(any('patch' in a for a in self.calls))

    def test_option_and_path_names_never_connect(self):
        cases = [('namespace', self.args('status')), ('service', self.args('status')), ('instance', self.args('validity','fabric','--seconds','180')), ('name', self.args('snapshot','Node','worker')), ('subject_namespace', self.args('snapshot','Service','web','--subject-namespace','apps'))]
        for field, a in cases:
            original = getattr(a, field)
            for value in ('--context=foreign', '--kubeconfig=/tmp/foreign', '../other', 'a/b', '.', 'Upper', 'a'*64):
                setattr(a, field, value)
                with self.subTest(field=field,value=value), patch.object(cli.subprocess,'run') as invoke, self.assertRaises(ValueError):
                    cli.run(a)
                invoke.assert_not_called()
            setattr(a, field, original)

    def test_node_subdomain_and_numeric_service_are_safe(self):
        with patch.object(cli.subprocess,'run',side_effect=self.kube):
            cli.run(self.args('snapshot','Node','worker.example'))
            cli.run(self.args('snapshot','Service','1web','--subject-namespace','apps'))
        self.assertTrue(all('--kubeconfig=owner' in c and '--context=customer' in c for c in self.calls))

    def test_invalid_commands_never_connect(self):
        for args in [('snapshot','Service','web'),('validity','fabric','--seconds','29'),('validity','fabric','--seconds','180','--apply')]:
            with patch.object(cli.subprocess,'run') as call, self.assertRaises(ValueError):
                cli.run(self.args(*args))
            call.assert_not_called()

if __name__=='__main__': unittest.main()
