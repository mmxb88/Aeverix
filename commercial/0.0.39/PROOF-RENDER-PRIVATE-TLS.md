# Render private TLS transport rehearsal

On 2026-11-30, the original AEVRIX Sandbox private service and the existing
public edge ran a bounded **synthetic** transport rehearsal through their
Web Shells. The running applications were not restarted or reconfigured.
The existing [receipt-to-licence rehearsal](PROOF-RELAY-DELIVERY.md) is a
separate, local application-layer test.

The private Shell verified the exact service ID and private-service type,
resolved the exact Render discovery record to a single RFC1918 IPv4 address,
and bound an ephemeral port only on that address. The test generated a
temporary RSA 3072-bit certificate with the internal hostname as its DNS SAN,
under an owner-only temporary directory. Only the public certificate and its
SHA-256 were used at the edge. The private key remained on the private
instance and the temporary directory was cleaned by normal process exit.

From the **existing edge instance**, using the canonical internal service
hostname for the connection:

| Scenario | Observed |
| --- | --- |
| System trust only, no fixture certificate | TLS certificate verification refused |
| Fixture certificate trusted, wrong server name | TLS certificate verification refused |
| Correct hostname, fixture certificate and SHA-256 | TLS 1.3 and expected fixed synthetic reply |
| After the one successful reply and normal server exit | Connection refused on the former test port |

The only application payload was a fixed synthetic marker. This was not the
production listener, its fixed port, the deployed relay's webhook envelope,
a real Stripe delivery, or a production licence issue. No Stripe calls,
customer material, persistent disk writes, deploys, restart, payment or sales
activation. No service or secrets were provisioned. No public ingress was
created.

**Next gate:** run the actual relay and inbox on Render with isolated
fixtures, then commission the closed production receiver with independently
provisioned secrets. Test real provider delivery and customer fulfilment
before enabling Checkout.

[Render private networking reference](https://render.com/docs/private-network)
