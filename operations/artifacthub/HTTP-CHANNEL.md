# Exact-archive HTTP Helm channel

The standard HTTP Helm channel is
`https://pillars-infra.github.io/advanced-fabrics-core`. It retains the same
Artifact Hub repository ID as the OCI channel. Every initial archive is fetched
as the original reviewed OCI chart layer and must match that layer's digest;
no archive is rebuilt and no version is invented. The JSON index is valid YAML
and contains complete real Helm metadata plus immutable archive checksums.

Enable GitHub Pages for this repository with workflow builds. After merging the
isolated maintenance workflow, dispatch `helm-pages.yaml` with
`mode=reviewed-history` and the accepted digest of `mirror-plan.json`. Read back
`index.yaml`, `artifacthub-repo.yml` and every archive over public HTTPS before
changing Artifact Hub's existing registration to the HTTP base URL.

Future OCI releases must synchronize this index only **after** the immutable
OCI manifest is successfully published. The reusable workflow accepts
`mode=append-release`, `version`, `expected_manifest_digest` and the accepted
historical plan digest. It downloads the exact published archive from
`ghcr.io/pillars-infra/charts/advanced-fabric`, downloads and verifies the complete
previous HTTP history, and merges without changing old archive bytes or index
entries. It fails if prior history is missing, a prior version changes, or the
new published tag/config/digest disagree. Repeating identical input leaves the
index bytes unchanged.

A release workflow can call this reusable workflow as a downstream job using
its published manifest digest; it must grant `pages: write` and `id-token: write`
to the deployment job. Until that publisher change is reviewed and merged,
maintainers can explicitly synchronize an already-published release:

```sh
gh workflow run helm-pages.yaml --repo pillars-infra/advanced-fabrics-core \
  --ref main -f mode=append-release -f expected_plan_digest=sha256:<accepted-plan> \
  -f version=<released-version> -f expected_manifest_digest=sha256:<published-manifest>
```

Do not independently repackage the chart in a parallel tag workflow: that can
produce different gzip archive bytes and race the actual OCI publisher. The
HTTP channel never changes the original OCI artifact, runtime, signed release
or cluster configuration. A missing metadata refresh is not fixed by forging a
software version or mutating an old Helm archive. Public GitHub Pages and OCI
registries are separate distribution mechanisms; inspect actual Artifact Hub
tracking and publisher verification after updating its registration.
