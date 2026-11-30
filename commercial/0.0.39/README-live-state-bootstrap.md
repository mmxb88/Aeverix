# AEVRIX Professional — private Live state initialization

This candidate adds an explicit, one-time initializer. Do not use it as a service start command or execute it in the Sandbox service. Checkout remains closed. The command does not call Stripe or Google, register a webhook, or issue licenses:

    python -B -m server.live_state_bootstrap

Run only after verifying that the private service is no longer running a Sandbox workload, that its rollback is documented, and that the complete, separate Live environment is installed. The exact private service is pinned in live_render_runtime.py. The mount must be /var/data; the preregistered /var/data/aevrix-live-v1 directory must be empty and private to the service UID. Do not modify Sandbox state, permissions or secrets for this command.

The initializer stages and validates all four SQLite stores together, takes an exclusive initialization lock and publishes without overwriting existing paths. It fsyncs the stores and directory before promoting the ready marker; production composition refuses missing or incomplete markers. It deliberately refuses a rerun after a partial publish. If interrupted, keep Checkout closed, preserve the entire state for review, and use the staged rollback procedure. Never clear a marker or delete any database just to get the service to start. This initializer does not replace external backups.

Test locally with python -B -m unittest -v test_live_state_bootstrap test_live_render_runtime. The existing synthetic fixtures cannot establish Render readiness or Stripe authorization.

Validation on Linux against commercial review base e1b9f705: 443/443 tests in 49.468 s; suite log SHA-256 a14084be292afe6024e5728d13fc38c5e17384b250ec7d4a8b2ab6f363ffc1ad. Five new initializer cases cover one-time commit/readback, refusal of mixed/wrong configuration, partial publication, concurrent initialization and missing/pending Live markers. No production execution.
