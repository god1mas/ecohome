# Phase 2.06 — Antarmuka rumah interaktif

Halaman `Simulasi Rumah` tersedia pada navigasi desktop dan seluler. Hotspot semantik di atas sakelar dinding, remote AC, sakelar kipas, sensor, jendela, dan jam kamar memakai kontrol backend yang sama dengan halaman Perangkat/Pengaturan. Mode Simulasi tetap terhubung ke Wokwi; kontrol sensor memerlukan ack ESP32 dan data segar. Perangkat tidak diperlihatkan ON sebelum ack/telemetri terkonfirmasi. Halaman Perangkat tetap tersedia.

TypeScript, lint, dan build: PASS. Pemeriksaan visual browser, klik enam perangkat ke LED Wokwi, keyboard, serta responsive aktual: PENDING pada tahap ini; akan diulang dalam QA 2.09. Tidak ada klaim integrasi Wokwi v2 sampai firmware privat dan ACL terpasang.
