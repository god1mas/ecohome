# Changelog

## Unreleased — EcoHome v2.0 development (`develop/v2.0`)

- ESP32-backed Live/Simulation sensor mode, per-room overrides, raw/effective telemetry, correlated sensor acknowledgments, and four exact MQTT ACL rules to apply in EMQX.
- Backend-authoritative Jakarta virtual clock with 1×/10×/60×/120× acceleration, pause/reset/seek, and safe restart/offline handling.
- Editable recurring daily schedules with five templates, ack tracking, priority holds, cooldown conflict handling, and bounded local persistence.
- Three original responsive 2D SVG rooms with semantic appliance/sensor/clock hotspots and confirmed-state visuals.
- Separate Live and virtual-time energy histories; contextual Decision Tree suggestions remain user approved.
- Connection/activity monitor and acknowledged demo scenarios; offline demonstration remains a manual Wokwi exercise.

No stable v2 tag has been created. External firmware upload and broker authorization are pending; v1.0 remains the stable baseline. This academic prototype is not production-ready.
