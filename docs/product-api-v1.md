# Product API v1 candidate protocol

`api/openapi.yaml` is the contract source. `api/openapi.json` is a deterministic
JSON rendering embedded with the offline Scalar assets at `/docs`. The product
API is independently deployable; it has no service-backend dependency. Existing
Among QUIC/mTLS data-plane identity and trust are outside this protocol.

The HTTP client uses only an explicit product endpoint and bearer-token file. It
never reads kubeconfig, launches kubectl, or embeds a Kubernetes credential. The
service adapter directly calls Kubernetes HTTPS with a scoped ServiceAccount
credential and CA, reading the rotating token file for each request. Redirects
are disabled on both clients. Default listening is loopback. External endpoints
must use HTTPS via reviewed service/Ingress termination; loopback HTTP is for
isolated validation. API authentication is independent from adapter credentials.

`POST /v1/plans` performs actual Kubernetes `dryRun=All` and returns
`planID,planDigest,target:{uid,revision},etag,delta,desired,expiresAt`.
`target.revision` is an opaque API resource version. The strong quoted ETag hashes
`uid:revision`. The digest hashes the canonical intent, target identity/revision,
and expiry. Plans expire after 120 seconds by default (PRODUCT_PLAN_TTL_SECONDS permits
1–300 seconds for isolated validation or deployment policy) (Unix epoch seconds); unexecuted plans
are memory-only and disappear on service restart. Capacity is 128 pending plans and 8 MiB of serialized plan state (configurable
with PRODUCT_PLAN_CACHE_BYTES, bounded to 1 KiB–32 MiB). Expired plans are
collected before accounting; exceeding either bound returns 429.

`POST /v1/operations` requires `{planID,planDigest}`, `If-Match`, and an
`Idempotency-Key` of 8–128 ASCII alphanumerics, `_` or `-`. Missing If-Match is 428;
a stale target/ETag is 412. A post-read concurrent API conflict is 409, without
retry or force. The UID/resourceVersion CAS changes only the planned field and
atomically stores its idempotency receipt on the same target. Same key/plan/digest
returns the same operation ID after restart; a different plan using the key is
409. A copied ledger on a different target UID cannot authorize replay.

Successful records retain idempotency for 24 hours. Only expired records can be
collected; 128 live records or 64 KiB causes 507, with no silent eviction. After
the window an old plan is already expired or absent, so it cannot execute again.
This candidate needs an explicit reviewed operator retention process before high
volume production use. It does not mutate an existing chart or publish a runtime.

Operation state distinguishes acceptance from convergence:

- `desired.revision` hashes the product intent; `desired.state` is that intent.
- `delivery.state=persisted` acknowledges storage only. Its resourceRevision is
  nullable because a transaction cannot atomically record its own new opaque RV.
- `observed.revision/state` remain null until a product-controller consumption
  observer exists. Delivery readback is not such an acknowledgement.
- `status=reconciling` is honest until that observer establishes readiness.
- `verification.state=not_run` remains separate from `consumerVerified` and does
  not assert working DNS, peering, routes or traffic.

Fabric is observe-only. `freshness.set` edits evidence validity, never routing.
The existing supported Observation API is reused for domain observations.
No endpoint returns Secret objects, kubeconfig, tokens, or a raw CRD spec.

The new candidate does not replace previously accepted CLI executables. It is a
vertical API migration with explicit coverage, not a claim that all controllers,
installation lifecycle, packaging or release flows have migrated.

Fabric/Among currently use one single-tenant operator bearer token per API
instance. They do not implement reader/operator token separation, OIDC, or
per-caller roles. Scoped adapter ServiceAccounts are a separate permission layer.
