# Changelog

## Unreleased — EcoHome v2.0 development (`develop/v2.0`)

- Refined to one normal Simulation Mode: bounded automatic ESP32 negotiation, virtual clock throughout UI, and simulation-only energy analytics. Raw sensor readings and legacy Live records remain separate.
- Added 30-minute default manual priority with configurable duration/persistent option, per-device and global release without changing device state or enabling automation, and explicit schedule skip reasons.
- Added explicit AI priority takeover with backend revalidation and matching ESP32 acknowledgment, plus priority controls in interactive rooms and Perangkat.
- Final QA: reject direct device commands for stale or non-session room telemetry and unconfirmed v2 simulation mode; advisory actions also require current-session telemetry. Virtual energy now reports excluded interval duration/count as unmeasured instead of misleading zero. No new dependency or protocol topic was added.

- ESP32-backed Live/Simulation sensor mode, per-room overrides, raw/effective telemetry, correlated sensor acknowledgments, and four exact MQTT ACL rules to apply in EMQX.
- Backend-authoritative Jakarta virtual clock with 1×/10×/60×/120× acceleration, pause/reset/seek, and safe restart/offline handling.
- Editable recurring daily schedules with five templates, ack tracking, priority holds, cooldown conflict handling, and bounded local persistence.
- Three original responsive 2D SVG rooms with semantic appliance/sensor/clock hotspots and confirmed-state visuals.
- Separate Live and virtual-time energy histories; contextual Decision Tree suggestions remain user approved.
- Connection/activity monitor and acknowledged demo scenarios; offline demonstration remains a manual Wokwi exercise.

No stable v2 tag has been created. The user confirmed private firmware compilation, broker ACL permissions, AI priority takeover, sensor restoration, six scheduled acknowledgments, virtual energy accumulation, and Wokwi Pause/Resume; automatic simulation negotiation was also directly checked after a Wokwi restart. Deliberate ESP32 WiFi outage and complete live proof of release without unintended appliance action remain open. V1.0 remains the stable baseline. This academic prototype is not production-ready.
