# Dedicated native Render production gateway

This rollout replaces, not renames, the old Sandbox-named public gateway. The Live webhook module checks the exact new Render service ID and native HTTPS host. It refuses the old runtime identity and the old Host header. The public service holds only its relay credential and pin, never a Stripe signing or API key. Checkout and license routes remain closed during webhook-only readiness. Neither this commit nor application liveness constitutes payment or fulfillment evidence.

Targeted loopback TLS relay test SHA-256: `6f0646ac3a5c7822f6d0874b190421198b2974ef166c3c17958444fd3ce3c6b3`.
