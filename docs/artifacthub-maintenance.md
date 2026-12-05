# Artifact Hub registry maintenance

Artifact Hub indexes a Helm OCI chart at the exact registered URL, one
repository per chart. Moving Git history does not move that registry or update
an Artifact Hub registration. Keep the registered repository ID when updating
its URL to a registry that already contains the intended released versions.
A new owner namespace with no published charts is not a valid migration target.

The chart namespace also needs a separate `artifacthub.io` OCI tag containing
`artifacthub-repo.yml`, with the Artifact Hub repository ID and the official
repository-metadata layer media type. Including this file inside a Helm archive
or committing it in Git does not publish that tag. Missing repository metadata
can leave a chart indexed but its publisher unverified.

Normal chart releases publish this metadata to the same resolved namespace as
the chart. The metadata-only workflow remains available to refresh publisher
metadata without replacing any immutable Helm version. It authenticates through
GitHub Actions' package permission, which must actually cover the selected
namespace; an owner transfer does not grant a workflow access to old packages.

Observe the registered URL, repository ID, tracker timestamps and error fields
through Artifact Hub's API and authenticated control panel, then check the
actual OCI chart and metadata digests. After an update, wait for a real tracker
pass and inspect the package version and verified-publisher state. Do not infer
success from a Git commit, a successful upload alone, or a previously green
badge. Keep earlier failures and before/after receipts in restricted evidence.

Changing a registered URL to a namespace that has a different version history
can change which versions appear in Artifact Hub; it never deletes the original
OCI artifacts. Preserve old immutable references for existing installations.

References: [Helm OCI repositories](https://artifacthub.io/docs/topics/repositories/helm-charts/)
and [verified publishers](https://artifacthub.io/docs/topics/repositories/).
