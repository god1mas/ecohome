# Draft pull request summary

**Title:** Add ESP32-backed EcoHome v2 simulation, scheduling, and interactive rooms

The v1 dashboard could monitor and control devices but had no ESP32-confirmed sensor override, virtual clock, recurring schedule, room scene, or separate simulation-energy history. This development branch adds those capabilities while retaining v1 device topics and acknowledgments. Live and Simulation Modes both depend on Wokwi MQTT; raw and effective sensor readings are distinguishable; appliance visuals and schedule outcomes require ESP32 confirmation. The Live energy CSV is protected from simulation records, and AI actions remain user initiated.

Validation: 40 backend fixture tests; frontend TypeScript, ESLint and production build; firmware/circuit and MQTT/TLS static checks; pip check; Chrome responsive screenshots at 360/390/768/1440 with no horizontal overflow or console errors, keyboard hotspot activation and reduced-motion behavior; 136 eligible-source files scanned with zero secret findings. The authenticated broker ACL probe currently fails the four new exact v2 allow cases (15/17 per account); Wokwi v2 runtime therefore remains pending. See `docs/verification/v2-phase-2.09.md` for evidence and exact completion steps.

Review focus: firmware ArduinoJson compatibility in private Wokwi, EMQX exact ACL rows, sensor ack correlation, scheduler priority/replay safety, and Live/virtual energy isolation. Do not merge this draft into `main` or create a stable v2 tag until live checks pass and the user approves.
