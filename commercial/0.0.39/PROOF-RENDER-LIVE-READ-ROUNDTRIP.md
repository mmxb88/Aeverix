# Hosted Stripe Live read-only proof, 2026-11-30 UTC

Existing private Render service in Tiktak888. No public deployment, subscription, invoice, charge or sale.

- First no-secret diagnostic `dep-dc6j8op5efls73925lgg` refused startup. Original Sandbox stayed live and settings were restored. Exact reason was not observable in that revision.
- Corrected isolated no-secret diagnostic `dep-dc6jae61egvs73fanjv0` live at commit `7d28d4a04548aa6ed569ff37a22413fcc1c3125e`. Render Shell preflight confirmed this exact commit, approved diagnostic mode, TTY and no Sandbox/ambiguous or persisted Live key.
- The restricted Live key already in the owner’s unlinked group was entered in a masked, ephemeral process. No service environment/group binding, no logging or storing of value. Stripe authenticated exactly six HTTPS GET requests; status 200 with empty records for Checkout Sessions, Subscriptions, Invoices, Invoice Payments, Payment Intents and Charges. 0 returned records, 0 writes. Different from the earlier connector-only test. This does not test Live checkout creation, real webhooks, license issuance, renewals, activated sales or key write permissions.
- The Sandbox config backup remained unlinked; both OAuth values were compared browser-locally with their restored copies. Exact previous branch, build and start settings remained restored, automatic deploy off. Rollback `dep-dc6jbke1egvs73faruu0` reached live at `3438ae43e81284bab6b89567c0143a93cba1be07`. Original mounted storage left intact. No public edge, pricing, Stripe account, or payment settings were mutated.
