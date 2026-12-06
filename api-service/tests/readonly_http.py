"""Actual native API + synthetic TLS adapter QA; never a real cluster test."""
import argparse
import http.server
import json
import os
from pathlib import Path
import secrets
import socket
import ssl
import subprocess
import tempfile
import threading
import time
import urllib.error
import urllib.request


def free_port():
    with socket.socket() as sock:
        sock.bind(('127.0.0.1', 0))
        return sock.getsockname()[1]


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--binary', default='api-service/target/debug/fabric-api')
    p.add_argument('--docker-image')
    a = p.parse_args()
    calls = []
    instance = {'metadata': {'uid': 'synthetic-existing', 'resourceVersion': '42', 'annotations': {}},
                'spec': {'mode': 'guarded-apply', 'applyEnabled': True, 'componentAPI': {'validitySeconds': 300}}}
    class Adapter(http.server.BaseHTTPRequestHandler):
        def log_message(self, *_): pass
        def do_GET(self):
            calls.append('GET')
            value = instance if '/advancedfabrics/' in self.path else {'ready': True, 'subjects': []}
            body = json.dumps(value).encode()
            self.send_response(200); self.send_header('Content-Length', str(len(body))); self.end_headers(); self.wfile.write(body)
        def do_PATCH(self):
            calls.append('PATCH'); self.send_error(403)
    with tempfile.TemporaryDirectory() as folder:
        root = Path(folder)
        def openssl(*args):
            subprocess.run(['openssl', *args], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        openssl('req', '-x509', '-newkey', 'rsa:2048', '-nodes', '-keyout', str(root/'ca.key'), '-out', str(root/'ca.crt'), '-days', '1', '-subj', '/CN=Synthetic QA CA', '-addext', 'basicConstraints=critical,CA:TRUE', '-addext', 'keyUsage=critical,keyCertSign,cRLSign', '-addext', 'subjectKeyIdentifier=hash', '-addext', 'authorityKeyIdentifier=keyid:always')
        openssl('req', '-new', '-newkey', 'rsa:2048', '-nodes', '-keyout', str(root/'tls.key'), '-out', str(root/'tls.csr'), '-subj', '/CN=localhost')
        (root/'extensions').write_text('basicConstraints=critical,CA:FALSE\nkeyUsage=critical,digitalSignature,keyEncipherment\nextendedKeyUsage=serverAuth\nsubjectKeyIdentifier=hash\nauthorityKeyIdentifier=keyid:always,issuer\nsubjectAltName=DNS:localhost,DNS:host.docker.internal,IP:127.0.0.1\n')
        openssl('x509', '-req', '-in', str(root/'tls.csr'), '-CA', str(root/'ca.crt'), '-CAkey', str(root/'ca.key'), '-CAcreateserial', '-out', str(root/'tls.crt'), '-days', '1', '-extfile', str(root/'extensions'))
        token = secrets.token_urlsafe(48)
        (root/'token').write_text(token); (root/'sa').write_text('synthetic-service-identity')
        for f in root.iterdir(): f.chmod(0o600)
        adapter = http.server.ThreadingHTTPServer(('127.0.0.1', 0), Adapter)
        server_tls = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER); server_tls.minimum_version = ssl.TLSVersion.TLSv1_3
        server_tls.load_cert_chain(root/'tls.crt', root/'tls.key'); adapter.socket = server_tls.wrap_socket(adapter.socket, server_side=True)
        thread = threading.Thread(target=adapter.serve_forever, daemon=True); thread.start()
        client_tls = ssl.create_default_context(cafile=str(root/'ca.crt')); client_tls.minimum_version = ssl.TLSVersion.TLSv1_3
        try:
            for readonly in [True, False]:
                port = free_port(); mount = '/fixture' if a.docker_image else str(root)
                kube_host = 'host.docker.internal' if a.docker_image else '127.0.0.1'
                env = dict(os.environ, PRODUCT_KUBE_URL=f'https://{kube_host}:{adapter.server_port}',
                    PRODUCT_KUBE_CA_FILE=mount+'/ca.crt', PRODUCT_SA_TOKEN_FILE=mount+'/sa', PRODUCT_API_TOKEN_FILE=mount+'/token',
                    PRODUCT_TLS_CERT_FILE=mount+'/tls.crt', PRODUCT_TLS_KEY_FILE=mount+'/tls.key', PRODUCT_INSTANCE='advanced-fabric',
                    PRODUCT_NAMESPACE='legacy-fabric', PRODUCT_OBSERVATION_SERVICE='existing-observation', PRODUCT_READ_ONLY=str(readonly).lower(),
                    PRODUCT_LISTEN='0.0.0.0:17881' if a.docker_image else f'127.0.0.1:{port}')
                command = [str(Path(a.binary).resolve())]
                if a.docker_image:
                    container_name = 'fabric-readonly-qa-' + secrets.token_hex(6)
                    command = ['docker', 'run', '--name', container_name, '--rm', '--pull=never', '-p', f'127.0.0.1:{port}:17881', '-v', f'{root}:/fixture:ro', '-v', f'{Path(a.binary).resolve()}:/fabric-api:ro']
                    for key in env:
                        if key.startswith('PRODUCT_'): command += ['-e', key]
                    command += [a.docker_image, '/fabric-api']
                with (root/'process.log').open('wb') as log:
                    proc = subprocess.Popen(command, env=env, stdout=log, stderr=log)
                    def request(path, body=None, auth=True):
                        headers = {'Authorization':'Bearer '+token} if auth else {}
                        if body is not None: headers['Content-Type']='application/json'
                        req = urllib.request.Request(f'https://localhost:{port}'+path, headers=headers, data=None if body is None else json.dumps(body).encode())
                        try:
                            with urllib.request.urlopen(req, context=client_tls, timeout=2) as response: return response.status, json.load(response)
                        except urllib.error.HTTPError as response: return response.code, json.load(response)
                    try:
                        last_start_error = None
                        for _ in range(60):
                            try: request('/openapi.json', auth=False); break
                            except (OSError, urllib.error.URLError) as error:
                                if isinstance(getattr(error, "reason", None), ssl.SSLCertVerificationError): raise
                                last_start_error = str(error)
                                time.sleep(.2)
                        else:
                            log.flush()
                            raise AssertionError('native API did not start: '+str(last_start_error)+'; '+(root/'process.log').read_text()[-2000:])
                        code, value = request('/v1/status')
                        if readonly:
                            assert code == 200 and value['mode']=='guarded-apply' and value['readOnly'] is True and value['freshnessSeconds']==300
                            assert request('/v1/subjects')[0] == 200
                            assert request('/v1/status', auth=False)[0] == 401
                            assert request('/v1/plans', {'action':'freshness.set','target':'advanced-fabric','parameters':{'seconds':301}})[0] == 403
                            assert request('/v1/operations', {'planID':'none','planDigest':'none'})[0] == 403
                        else: assert code == 409
                    finally:
                        proc.terminate()
                        try: proc.wait(timeout=10)
                        except subprocess.TimeoutExpired: proc.kill(); proc.wait()
                        if a.docker_image:
                            subprocess.run(['docker', 'rm', '-f', container_name], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            assert 'PATCH' not in calls and instance['spec']['mode']=='guarded-apply' and instance['spec']['applyEnabled'] is True
        finally:
            adapter.shutdown(); adapter.server_close(); thread.join(timeout=5)
    print(json.dumps({'fixture':'synthetic TLS adapter, not a cluster','activeRead':'passed','mutationRejected':'passed','defaultGuard':'passed','adapterPatchRequests':calls.count('PATCH')}))


if __name__ == '__main__': main()
