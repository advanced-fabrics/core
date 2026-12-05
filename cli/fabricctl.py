#!/usr/bin/env python3
"""Read the supported AdvFab Observation API using customer Kubernetes identity."""
import argparse
import json
import os
import re
import subprocess
import sys
from urllib.parse import quote


def parser():
    p = argparse.ArgumentParser(prog='fabricctl', description=__doc__)
    p.add_argument('--version', action='version', version='fabricctl 0.1.0-dev')
    p.add_argument('--kubeconfig', required=True)
    p.add_argument('--context', required=True)
    p.add_argument('--namespace', required=True, help='Observation API namespace')
    p.add_argument('--service', default='advanced-fabric-observation-api')
    p.add_argument('--port', type=int, default=8080)
    p.add_argument('--receipt')
    s = p.add_subparsers(dest='command', required=True)
    s.add_parser('status')
    subjects = s.add_parser('subjects')
    subjects.add_argument('--kind', choices=('Node', 'Service'), default='Node')
    snapshot = s.add_parser('snapshot')
    snapshot.add_argument('kind', choices=('Node', 'Service'))
    snapshot.add_argument('name')
    snapshot.add_argument('--subject-namespace')
    s.add_parser('relationships')
    s.add_parser('episodes')
    validity = s.add_parser('validity', help='Adjust evidence freshness only; never changes routes')
    validity.add_argument('instance')
    validity.add_argument('--seconds', type=int, required=True)
    validity.add_argument('--apply', action='store_true')
    validity.add_argument('--expected-cluster-uid')
    validity.add_argument('--expected-instance-uid')
    return p


def dns_name(value, field, subdomain=False):
    maximum = 253 if subdomain else 63
    if not isinstance(value, str) or not 1 <= len(value) <= maximum:
        raise ValueError(field + ' must be a Kubernetes DNS name')
    labels = value.split('.') if subdomain else [value]
    if any(len(label) > 63 or not re.fullmatch(r'[a-z0-9](?:[-a-z0-9]*[a-z0-9])?', label) for label in labels):
        raise ValueError(field + ' must be a Kubernetes DNS name')


def run(a):
    dns_name(a.namespace, 'namespace')
    dns_name(a.service, 'Observation API Service name')
    if a.command == 'snapshot':
        dns_name(a.name, 'subject name', subdomain=a.kind == 'Node')
        if a.kind == 'Service' and a.subject_namespace:
            dns_name(a.subject_namespace, 'subject namespace')
    if a.command == 'validity':
        dns_name(a.instance, 'instance name', subdomain=True)
    if not 1 <= a.port <= 65535:
        raise ValueError('port must be between 1 and 65535')
    if a.command == 'snapshot' and a.kind == 'Service' and not a.subject_namespace:
        raise ValueError('Service snapshots require --subject-namespace')
    if a.command == 'validity':
        if not 30 <= a.seconds <= 3600:
            raise ValueError('seconds must be between 30 and 3600')
        if a.apply and (not a.expected_cluster_uid or not a.expected_instance_uid):
            raise ValueError('--apply requires --expected-cluster-uid and --expected-instance-uid')
    def kube(*args):
        r = subprocess.run(['kubectl', '--kubeconfig=' + a.kubeconfig, '--context=' + a.context, '--request-timeout=20s', *args], capture_output=True, text=True, timeout=30)
        if r.returncode:
            raise ValueError(r.stderr.strip() or 'kubectl failed')
        return json.loads(r.stdout)
    cluster = kube('get', 'service', 'kubernetes', '-n', 'default', '-o', 'json')['metadata']['uid']
    if a.command == 'validity':
        resource = 'advancedfabric.networking.advfab.org'
        current = kube('get', resource, a.instance, '-o', 'json')
        metadata = current['metadata']
        if current['spec'].get('mode') != 'observe-only' or current['spec'].get('applyEnabled'):
            raise ValueError('This CLI only edits observe-only instances with applyEnabled=false')
        if a.expected_cluster_uid and a.expected_cluster_uid != cluster:
            raise ValueError('Target cluster UID does not match preview')
        if a.expected_instance_uid and a.expected_instance_uid != metadata['uid']:
            raise ValueError('Target instance UID does not match preview')
        patch = {'metadata': {'uid': metadata['uid'], 'resourceVersion': metadata['resourceVersion']}, 'spec': {'componentAPI': {'validitySeconds': a.seconds}}}
        args = ['patch', resource, a.instance, '--type=merge', '-p', json.dumps(patch), '-o', 'json']
        if not a.apply:
            args += ['--dry-run=server']
        changed = kube(*args)
        observed = kube('get', resource, a.instance, '-o', 'json') if a.apply else changed
        if observed['metadata']['uid'] != metadata['uid'] or observed['spec']['componentAPI']['validitySeconds'] != a.seconds:
            raise ValueError('Readback differs from requested evidence validity')
        return {'version': 1, 'clusterUID': cluster, 'instanceUID': metadata['uid'], 'command': a.command, 'mode': 'observe-only', 'delivery': 'applied' if a.apply else 'server-dry-run', 'patch': patch, 'observedSpec': observed['spec'], 'functionalVerification': 'unverified'}
    path = {'status': '/healthz', 'subjects': '/api/v1/subjects', 'relationships': '/api/v1/relationships', 'episodes': '/api/v1/episodes'}.get(a.command)
    if a.command == 'subjects' and a.kind == 'Service':
        path += '?kind=Service'
    if a.command == 'snapshot':
        parts = ['service', a.subject_namespace, a.name] if a.kind == 'Service' else ['node', a.name]
        path = '/api/v1/subjects/' + '/'.join(quote(v, safe='') for v in parts) + '/snapshot'
    prefix = '/api/v1/namespaces/' + quote(a.namespace, safe='') + '/services/' + quote(a.service, safe='') + ':' + str(a.port) + '/proxy'
    body = kube('get', '--raw', prefix + path)
    return {'version': 1, 'clusterUID': cluster, 'context': a.context, 'namespace': a.namespace, 'command': a.command, 'mode': 'observe-only', 'observation': body}


def main():
    a = parser().parse_args()
    try:
        result = run(a)
        body = json.dumps(result, indent=2) + '\n'
        if a.receipt:
            fd = os.open(a.receipt, os.O_WRONLY | os.O_CREAT | os.O_TRUNC | getattr(os, 'O_NOFOLLOW', 0), 0o600)
            with os.fdopen(fd, 'w') as f:
                os.fchmod(f.fileno(), 0o600)
                f.write(body)
        print(body, end='')
    except (ValueError, OSError, subprocess.SubprocessError, KeyError) as exc:
        print(json.dumps({'error': str(exc)}), file=sys.stderr)
        return 1
    return 0

if __name__ == '__main__':
    sys.exit(main())
