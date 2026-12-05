# Customer-owned DNS and bounded observation

DNS may be enabled with `advancedFabric.dns.enabled: true` while
`advancedFabric.enabled` remains false. It consumes the customer's Kubernetes
Service/EndpointSlice API and configured upstream resolvers directly. There is
no service-backend or observation-controller dependency.

Set `advancedFabric.dns.namespace` to an existing runtime namespace. With
`advancedFabric.dns.certificate.create: false`, provision the Secret named by
`advancedFabric.dns.doh.caSecretName` there using `tls.crt` and `tls.key`.
The certificate must cover the configured Service IP and service names. Clients
must explicitly trust its issuing CA. This mode renders no cert-manager objects;
certificate issuance, trust distribution and renewal belong to the customer.
The default retains cert-manager issuance and the existing HA replica budget.

For a single-node **evaluation**, set all three explicitly:

```yaml
advancedFabric:
  enabled: false
  dns:
    enabled: true
    namespace: customer-network
    certificate: {create: false}
    singleNode: true
    replicas: 1
    pdbMinAvailable: 0
    doh: {caSecretName: customer-dns-tls}
```

This mode provides no high availability. Non-evaluation profiles continue to
require at least two replicas and one available replica in the disruption budget.
Use the chart's test hook and actual UDP/TCP/DoH consumer requests, including
service discovery, external resolution, negative answers and invalid trust.
Do not change cluster-wide DNS until the shadow Service passes acceptance.

The chart-only `advancedFabric.serviceTrafficWindow.enabled` and
`advancedFabric.nodeMeasurement.enabled` controls default to true. Resource
constrained evaluations can explicitly disable unused collectors. Combined with
`networkQuality.enabled: false`, the host agent and status publisher remain;
missing measurements stay unknown rather than becoming fabricated healthy
facts. Declare actual nodes in `advancedFabric.nodes`; an empty inventory is not
proof of healthy node discovery. `mode: observe-only` and `applyEnabled: false`
are required until routing changes have their own reviewed acceptance.
