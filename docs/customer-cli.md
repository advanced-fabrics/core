# fabricctl: AdvFab owner operations

Install the reviewed Python 3 script `cli/fabricctl.py` as `fabricctl` beside an
installed `kubectl`. It uses the owner's explicit Kubernetes identity and the
supported Observation API through the authenticated Kubernetes Service proxy.
It needs neither service-backend nor a public Observation API port. The owner
must already have `get` access to the Kubernetes fingerprint Service and
`services/proxy` for the selected API. The CLI creates no access grant.

```sh
fabricctl --kubeconfig owner.yaml --context customer --namespace advanced-fabric status
fabricctl --kubeconfig owner.yaml --context customer --namespace advanced-fabric subjects
fabricctl --kubeconfig owner.yaml --context customer --namespace advanced-fabric \
  --receipt snapshot.json snapshot Node worker
fabricctl --kubeconfig owner.yaml --context customer --namespace advanced-fabric \
  snapshot Service web --subject-namespace apps
```

Commands include `subjects --kind Node|Service`, `snapshot`, `relationships` and
`episodes`. JSON retains actual Unknown/Partial/stale evidence and includes the
target cluster UID; successful transport does not mean a healthy measured path.
An absent subject, missing permission or unavailable API exits nonzero.

Evidence freshness is an owner-operated daily setting:

```sh
fabricctl --kubeconfig owner.yaml --context customer --namespace advanced-fabric \
  --receipt preview.json validity advanced-fabric --seconds 180
fabricctl --kubeconfig owner.yaml --context customer --namespace advanced-fabric \
  --receipt applied.json validity advanced-fabric --seconds 180 --apply \
  --expected-cluster-uid '<preview clusterUID>' \
  --expected-instance-uid '<preview instanceUID>'
```

Edits default to real server dry-run, then require the preview's cluster and
instance UID for apply. A resourceVersion fence prevents overwriting a concurrent
change. Readback verifies delivery; verify a newly published assessment's
observedAt/validUntil interval separately. Only an observe-only instance with
applyEnabled=false can be edited; this changes evidence validity in the range
30–3600 seconds, never route selection or network mutation authorization. Keep a
single owner for these settings so a Git/Helm reconciler does not undo daily
changes. Receipts are private 0600 and can contain topology; keep them out of
public source control.

Live customer acceptance exercised all read commands, missing subject/input,
wrong target identities, freshness preview, actual update adopted in an
assessment and restoration. The minimal profile intentionally lacks network
quality/BGP evidence, so path assessments correctly remain Unknown rather than
being presented as healthy. Data-plane peering remained functional.

The real first installation also exposed an SSA compatibility issue: the API
server defaults downward-API fieldRef.apiVersion to v1. Declare that field
explicitly in the runtime chart so create-then-SSA delivery does not conflict
with the creator's defaulted ownership. New namespaces must be bootstrapped
explicitly by the customer installation flow.

Resource names and namespaces are validated as Kubernetes DNS names before any
subprocess runs. Option-like names and path traversal are rejected; explicit
kubeconfig/context values use equals-form kubectl flags to preserve their value
boundaries. Numeric-leading Service labels are passed to server validation.


The primary executable is `fabricctl`; the product remains Advanced Fabric.
`cli/advfab.py` is a compatibility entry that invokes the same implementation,
with the same flags, exit codes, customer identity, namespace checks, UID fences
and observe-only limits. Install it beside `fabricctl`, or create an `advfab`
symlink to the installed `fabricctl` script. New offline packages should vendor
`cli/fabricctl.py` as `fabricctl`; the compatibility wrapper is not a standalone
implementation to distribute on its own. No route, peer trust or guarded-apply
operation is added by the rename.

The primary runtime is the Rust single binary in `cli/rust`; see its build and
platform contract in [the native CLI guide](../cli/rust/README.md). Python scripts
remain reference/acceptance tools. `kubectl` is still required.

Install the same reviewed Rust executable as `fabricctl` and create an `advfab`
symlink beside it. Both names execute the same implementation. The Python
compatibility wrapper is a reference for source-script installations.
