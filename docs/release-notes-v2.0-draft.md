# EcoHome v2.0 draft release notes

**Development branch only:** `develop/v2.0`. This is a draft for academic review, not a production release or a stable tag. The v1.0 baseline and its tags remain unchanged.

V2 adds ESP32-processed per-room sensor overrides with raw/effective telemetry, a Jakarta virtual clock, editable recurring schedules with acknowledged MQTT actions, three illustrated interactive rooms, separate Live/virtual energy estimates, contextual synthetic-model advice, an IoT monitor, and guided demo scenarios. No database, app authentication, Docker, cloud deployment, external AI, or new heavy dependencies were introduced.

Local QA passed 40 backend tests, frontend typecheck/lint/build, firmware/MQTT static checks, dependency validation, and browser widths 360/390/768/1440 with zero overflow/errors. The source audit found no eligible-file secrets. Screenshots are in `docs/verification/screenshots/`.

**Release gates still open:** EMQX currently denies all four new v2 topic operations (authenticated ACL probe 15/17 per account; backend 4/5 subscriptions). The private Wokwi project has not been updated and v2 compilation/overrides/hotspot-to-LED/schedules/virtual energy are unverified live. Apply exact ACL rows and private firmware, then complete the live checklist in `docs/verification/v2-phase-2.09.md`. Rotate prototype MQTT passwords before any use outside the academic demo. Only after live verification and explicit user approval should a stable `v2.0.0` tag or merge to `main` be considered.
