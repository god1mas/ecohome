# Phase 2.08 — Monitor IoT dan skenario demo

`GET /api/monitor` memisahkan status API/MQTT dari kesegaran ESP32, lima langganan, timestamp/sequence per ruang, sumber sensor, hingga 20 ID perintah dan hasil ack terakhir per jenis. UI Pengaturan menampilkan status sinkronisasi dan aktivitas lokal. Tidak ada kredensial dalam respons.

Preset Pagi 05:50, Sore 17:55, dan Malam 20:55 mengatur jam virtual backend. Preset Siang Panas mengirim override suhu/gerakan ke ESP32 dan menunggu ack. Preset Potensi Boros mengirim override cahaya/gerakan dan perintah lampu ON, menunggu ack, lalu melepas prioritas manual agar saran AI bisa dipilih pengguna. Skenario offline hanya menampilkan instruksi Pause Wokwi; UI tidak memalsukan outage. Semua preset bergantung pada Mode Simulasi v2 terkonfirmasi, MQTT, dan tiga ruang segar.

Backend fixture regression: 40 passed; frontend TypeScript, ESLint, build: PASS. Uji preset terhadap Wokwi privat dan pemeriksaan visual: PENDING sampai firmware v2 dan ACL broker diterapkan. Preset jam tidak membuktikan jadwal berhasil; periksa ack dan LED secara terpisah.
