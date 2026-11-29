# AEVRIX website 0.0.33 — migration readiness, not deployed

## Observed Render state

Workspace confirmed by owner. The existing static site `aevrix` has a deployment marked live from 2026-11-28, commit `0703e01d6d76d7aec2bbc6ed266e8a269a289dea`. Its source is the old `mmxb8/Aevrix` repository, branch `main`; automatic deployment enabled. URL: https://aevrix-vq0b.onrender.com. Public HTTP reachability was not confirmed. The separate sandbox web service also references the old repository; its free instance is not suitable for a durable production SQLite store. No service changes made.

## Prepared site

Public directory `website/` contains only `index.html` and `style.css`. English landing page, pinned public 0.0.9 installation, Claude Desktop/VS Code configurations, explicit distinction between public core and private 0.0.29 candidate, $19 USD/month sandbox-only Professional price, no payment or download endpoint. No client-side scripts, forms, secrets, third-party assets or tracking code. A restrictive CSP meta tag is included. Responsive CSS is present, but visual browser validation is not complete: Chromium navigation was blocked by the environment. The 24 static/loopback HTTP checks passed; see `website-smoke-results.txt` and run `python recovery/website-smoke.py` from a checkout. External link destinations were inspected, not reached by this suite.

## Migration procedure (not executed)

1. Open the existing static site's settings in the confirmed workspace: https://dashboard.render.com/static/srv-dc5afu7f3r2c73e4vi80 . Confirm billing usage, payment method and applicable safeguards first: https://dashboard.render.com/billing . Render static deployment is free within included usage; bandwidth/build overages may be charged. Do not enable a paid plan or accept new costs without authorization.
2. If Render's dashboard permits changing the repository, connect the authorized private `mmxb88/Aeverix` repository, branch `main`, and disable automatic deployment until the first migration is verified. Grant only necessary repository access. If changing the repository is not supported, use a new static site only after budget checks and approval of the resulting URL. The connector exposes creation and deployment but not direct repository replacement or billing inspection. Do not bypass the suspended repository or make the private repository public.
3. Build command: `test -s website/index.html && test -s website/style.css`; publish directory: `website`. Never publish the repository root. No environment variables, custom domain, persistent disk, paid compute or payment integration are needed for this static site.
4. Deploy once after reviewing costs; confirm exact revision, `live` status, external HTTPS availability, content, stylesheet, navigation, mobile layout and absence of private paths. Keep the existing site intact until replacement is verified. Record evidence and only then update public links. No existing service has been deleted or suspended.

## Commercial gates

Do not expose the loopback beta on Render. Free web service filesystems are ephemeral, and the persistent invitation database cannot safely be stored there. A durable datastore, public gateway and authenticated Stripe runtime acceptance must be separately validated. No live Stripe charges, public Professional distribution or core relicensing in this milestone.
