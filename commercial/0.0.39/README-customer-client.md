# Operator-approved Sandbox customer CLI

The customer-side workflow now supports retrieving an invitation over TLS and subsequently reusing the saved private file for activation and download. No public signup or payment creation. The operator must first independently verify ownership of the completed Sandbox Checkout, prepare the existing private grant, and transmit the claim capability and independently trusted connection configuration over an authenticated private channel.

Use an existing private directory (POSIX mode 0700, equivalent private ACLs on Windows) and run from commercial/0.0.39:

```sh
python -m customer_client --config private/client.json --invitation-file private/invitation claim
python -m customer_client --config private/client.json --invitation-file private/invitation activate --license-file private/license
python -m customer_client --config private/client.json --invitation-file private/invitation download --license-file private/license --output private/professional.zip
```

Supply --ca-file before the subcommand only if an independently trusted private TLS CA is required. The client retains the existing trusted origin, TLS certificate/hostname verification, no redirects or proxies, and Ed25519 identity verification. Claim prompts interactively using getpass; do not put the capability in URLs, command arguments, logs or shell history. A successful claim response is bounded, must have exact JSON media type and no-store, correct content length, no transfer encoding or compression, and a canonical invitation token. Atomic private file writes preserve existing files on validation failure. Activation and download reject output aliases of protected inputs. On POSIX the invitation file is 0600; Windows private ACLs must be established independently. Files contain bearer credentials; protect and reconcile them, including backups. This client does not enforce parent-directory fsync or handle malicious local users controlling the private directory.

## Local validation

Python 3.13.5, cryptography 46.0.4. Six targeted tests in 0.706s, OK. Available combined subset: python -W error::ResourceWarning -m unittest discover -v, 65 tests in 2.431s, OK, exit 0. Log SHA-256 58c247c180c9a721835d392e0188b4ad096db23b9447728242eacbc740bf60a8.

New Git blobs:
- customer_client.py 76bdb24f558a869640e5e14bad44fa4664a8de9c
- test_customer_client.py f26e38d2a19064159a4bc05586cc7ba77bdecd04

The new tests check request authorization and private output, malformed capability before any network call, malformed responses preserving files, protected input paths, interactive prompt requirement, and an actual verified TLS loopback lifecycle with composed commercial WSGI app and real Ed25519 verification. The lifecycle includes denied claim before signed receipt, signed receipt, retrying the same claim, activation, synthetic archive delivery with a test-only patched client digest, refund denial with prior archive preserved, and revoked activation denial. The original archive was not available in this source subset; production digest pin remains unchanged. No external Stripe calls, public customer identity or payment flow, production deployment or real charges. Expected full suite 237, historical 172 not rerun. Next: operator-assisted onboarding workflow, actual hosted Sandbox end-to-end and full regression before considering commercial activation.
