# Production branding and isolated Yandex map viewer

This is a **production-profile-only** source set. The normal lab profile has no production branding model, no new canonical link, no map viewer or external SDK, and retains the original lab page/fallback. Production requires explicit public origin and owner branding configuration. No real owner details, Yandex key, certificates, SMTP or database secrets are shipped here.

## Owner-controlled local preparation

Create a new private deployment directory outside this checkout, Git and OneDrive. Put **owner-branding.json** in it, with exactly the following allowed keys (example values are synthetic):

    {
      "canonical_origin": "https://estate.invalid:18571",
      "contact_label": "Тестовый контакт",
      "public_phone": "+79990000001",
      "public_email": "owner@example.invalid",
      "public_whatsapp": "79990000001",
      "map_mode": "mock"
    }

The actual public origin must be a validated lower-case HTTPS hostname without path, query, user information, or explicit port; it must exactly match the application's estate.public.origin and the edge's approved host. Actual production rejects reserved .invalid/.test/.localhost/.example/.local hosts. The example is valid **only for a local explicit synthetic fixture** on a high port and the application startup marker ESTATE_PRODUCTION_LOCAL_TEST=explicit-local-fixture.

At least one contact is required. Phone: E.164, email: single constrained public address, WhatsApp: numeric ID without plus sign. No markup, arbitrary link schemes, control characters, owner-supplied scripts/styles or additional configuration keys are accepted.

Map mode:
- disabled: no SDK, empty edge public directory, /integrations/* denied. Address remains and form is available.
- mock: deterministic local fixture only (explicit synthetic flag and application marker). No external network.
- yandex: explicit owner production setup. In the same deployment directory place the **map-browser-key** file (validated fixed filename/format). Do not use any SMTP/DB/SSH/API server secret here. This browser key is necessarily visible in the map viewer's JSON and SDK request. Restrict it at Yandex to the exact approved site domain/referrer and quota before external release. Do not copy it into the repository. No key is required or permitted in disabled/mock mode.

From the project directory:

    python tools/branding/prepare_production.py --deployment-dir <absolute isolated deployment dir>

For the local sample only add:

    --synthetic-test

The generator does no network calls, refuses existing branding output and validates all inputs. It prepares:
- branding/branding.properties — validated public origin/contact/mode; **no map browser key**.
- branding/public/ — viewer HTML and allowed JS files, mock JS only in mock mode.
- branding/map-edge.conf — exact Nginx path locations; deny all other /integrations/ paths.
- branding/branding-manifest.json — hashes of generated files and mode (local deployment artifact, not committed).

The production Compose/edge consumes the generated file as /run/branding/branding.properties (read-only mandatory production config import), /brand-public (read-only) and /etc/nginx/production-map.conf included inside the trusted HTTPS server. The web application validates branding-origin equal to estate.public.origin, uses only typed values rendered by Thymeleaf, and does not receive the browser key. HTML canonical uses the trusted fixed origin + exact public request path without Host or query; robots/sitemap are handled by the production profile.

## Browser boundary

The normal page CSP remains self-only. A user click creates a separate iframe with sandbox=allow-scripts (not allow-same-origin); the address is passed in a URL fragment, not HTTP path/query. The viewer response also has CSP sandbox allow-scripts so direct opening stays isolated. Separate viewer CSP includes only the explicitly enumerated Yandex/tiles/geocode/static provider domains in yandex mode, no broad arbitrary HTTPS or unsafe-eval, form/action/base/object/frame restrictions, no-store, nosniff, strict-origin-when-cross-origin and same-origin framing. In mock mode scripts are self-only and connect-src none. External script/frame failure or timeout shows address and keeps the lead form independent.

**Actual external Yandex SDK, key domain/referrer authorization, quota and third-party CSP compatibility are not verified in this local preparation.** If the real SDK requires additional domains or a same-origin viewer, do not relax the parent site CSP or allow same-origin scripts in the same-origin sandbox. Inspect actual approved provider requests only in separately authorized external tests and consider a separately isolated provider origin if necessary. No external Yandex request was made in the supplied tests.

## Local verification

    python tests/production_branding_generator.py
    python tests/production_branding_viewer_contract.py
    mvn -o -Dtest=ProductionBrandingTest test

Generator covers disabled/mock and offline yandex preparation with synthetic key only, 17 invalid inputs refused and no overwrite. Loopback browser contract checks generated viewer CSP and opaque frame in Chromium/WebKit. The Java unit test validates canonical isolation and public contact input.

For the integrated synthetic HTTPS production fixture (not production data or mail delivery), use:

    python tests/production_branding_browser.py https://estate.invalid:18571

The browser uses an exact-host local blind CONNECT relay to 127.0.0.1 (preserves TLS SNI/Host; no MITM/DNS/external forwarding) and blocks all other network routes. The initial Chromium host-resolver harness failed before HTTP, while curl --resolve worked; the local relay corrected the test harness. It tests canonical/contact render at 360/1440, lazy map click, mocked marker, SDK error and hang, opaque iframe and no-JS fallback, form availability. Only if the fixture is confirmed synthetic and quarantine/no external delivery is active, append --allow-synthetic-submit to make one actual synthetic lead submission after map failure. The browser test requires the explicit .invalid high-port fixture and never targets live Yandex or any external site.

Owner branding inputs and generated browser-key artifacts remain on the authorized deployment host only. Production profile runtime, TLS certificate/real mail/provider verification, deployment and cutover stay separate operational gates.

## Actual integrated local fixture result

At 18:37:52 Moscow the no-submit production-profile browser acceptance passed on the synthetic HTTPS fixture (estate-test.invalid:18571, current secure test image c8039…), Chromium widths 360 and 1440. Fixed canonical on /, /form/, /1/ including probe query, public contact render without horizontal overflow, lazy mocked map marker render, viewer opaque CSP and parent isolation, SDK error and timed-out ready callback both visible fallback, form edit+consent still work, no-JS address/form. Zero page errors, zero external requests, zero rejected nonfixture CONNECTs. No POST in this test to avoid interfering with the edge team's single separate quarantine lead test. Actual mail delivery/HTTPS PRG tests belong to edge/runtime acceptance, not this branding report. Live Yandex SDK not tested.

Evidence: reports/production-branding-generator.json, reports/production-branding-viewer-contract.json, reports/production-branding-browser.json, reports/production-branding-browser.log, reports/production-branding-browser-first-harness.log; Maven ProductionBrandingTest 3 passed.
