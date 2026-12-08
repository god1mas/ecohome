# Phase 2.04 — Smart Scheduling

- Backend regression: 37 passed (fixture, including crossing multi-device, dedup, midnight, offline/restart, CRUD).
- Frontend TypeScript, ESLint, production build: PASS. Vite melaporkan peringatan ukuran bundle nonfatal.
- Live ESP32 schedule and multi-device ack: PENDING. Firmware v2 pada proyek Wokwi privat dan aturan ACL broker v2 belum terkonfirmasi diterapkan; tidak ada klaim runtime.
- Default jadwal: 05:00 AC kamar OFF; 06:00 semua lampu OFF; 18:00 semua lampu ON; 21:00 AC kamar ON; 22:00 lampu tamu dan dapur OFF. Jadwal Live awal nonaktif.
- Prioritas dan pemulihan dijelaskan di `docs/architecture/schedules.md`.

Uji manual: unggah firmware v2 ke Wokwi privat, terapkan empat aturan ACL v2 di EMQX, pastikan lima subscription backend terkonfirmasi dan tiga ruang v2 segar. Pilih Mode Simulasi, atur 17:59, kecepatan 60×, Play. Periksa tiga ID perintah pada aktivitas dan masing-masing ack positif serta LED terkonfirmasi. Pause, seek ke 18:01, lalu Play; jangan ada replay. Ulangi dengan override manual dan dengan MQTT diputus untuk memastikan prioritas serta penundaan aman. Lepas prioritas sebelum uji otomasi sensor.
