# AEVRIX Professional — temporary private Stripe diagnostic hold

This is an operator mode, not a public deployment or a sale route.
`python -B -m server.live_read_hold` serves only empty GET/HEAD `/healthz`
on the pinned private Render service and private address. The hold does not
write to the disk, contact Stripe, accept webhooks, issue licenses or open
Checkout. Run the separate operator probe only after state verification.

## Verified baseline before any change

- Private service `aevrix-sandbox-private-0vrm`, Oregon, existing disk,
  Blueprint-managed, automatic deploy disabled. Current Sandbox release per
  Render API: `dep-dc6g3m4ipgvc73crp1p0`, commit
  `3438ae43e81284bab6b89567c0143a93cba1be07`.
- Current private settings: branch `ops/render-sandbox-039`, root
  `commercial/0.0.39`, build
  `python -m pip install --only-binary=:all: -r requirements.txt`,
  start `python -B render_synthetic_rehearsal.py`.
- Current service settings show `AEVRIX_SANDBOX_OIDC_CLIENT_ID` and
  `AEVRIX_SANDBOX_OIDC_CLIENT_SECRET`. Only names inspected; no value
  retrieved. The Live key group is unlinked; the private Service Environment
  currently lists no groups available to link. Do not assume it can be
  linked until Render shows it as an eligible option.
- Dashboard historical rows and API were inspected. A rollback was not run.
  Rollback restores selected launch and deployment environment settings for
  that run, not current service settings or disk contents. See
  [Render rollback behavior](https://render.com/docs/rollbacks).

## Operator gate

Do not attach any Live secret or enter maintenance until the exact Sandbox
deployment and a separate recovery path for both current Sandbox secrets are
confirmed. Do not remove the only restorable copy. Do not apply Blueprint
sync during this operation. Keep public edge checkout closed.

1. Record explicit maintenance timing and preserve Sandbox config and disk.
2. With Sandbox stopped, configure this exact reviewed start command and
   `AEVRIX_PRIVATE_MODE=live-read-probe`, leaving the Live key unlinked. Start
   and check health, deny purchase paths and confirm no Sandbox or Live
   credential is available in this first deployment.
3. Then, on the private diagnostic service only, configure the previously
   staged read-only Live key through supported Render secrets tooling. If
   Render cannot link the group, do not copy the key through chat or the
   public edge. Resolve scope or use secure input into the exact diagnostic
   runtime. Reverify the service command and reject all mixed credentials.
4. Run `python -B -m server.live_key_probe` from the private Render shell.
   Record only filtered statuses; no write request or customer data.
5. On completion or any failure, remove/unlink Live input before returning
   to Sandbox. Restore exact current service settings and credentials
   separately from any deployment rollback. Verify Sandbox health and
   no Live value; leave both database directories intact.

Local validation: 458/458 on Linux in 53.755 seconds. Two new cases confirm
health-only loopback HTTP and pre-network refusal of mixed environments.
Suite SHA-256 `88a5eef1f1c28d571e76db3d6d09347197891e2fae72b8ac78d102dedcc2fe20`.
No hosted change or Live Stripe-key run.

## First hosted attempt and narrow corrective candidate

Render deployment `dep-dc6j8op5efls73925lgg` invoked the expected command but
refused startup with exit 3, before any key was loaded. The original Sandbox
deployment stayed live. Its previous start command and exactly four
configuration entries were restored from the verified private recovery copies.
The original log did not distinguish environment gating from private bind
failure; no exact cause is asserted.

For the diagnostic hold only, the corrective candidate removes startup DNS
and opens only the private Render liveness socket on the platform port after
validating the exact service identity and clean environment. This differs
from the actual Live relay listener and does not relax its private TLS
requirements. A blocked start now reports a fixed non-sensitive stage code.
Seven focused local tests passed, including negative cases for stage codes
and actual loopback HTTP closure. This revision was not deployed on Render.
