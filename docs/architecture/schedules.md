# Jadwal harian v2

`GET /api/schedules` mengembalikan lima templat awal, status `live_enabled`, penahanan manual/jadwal, perintah yang menunggu ack, dan status penyimpanan. `POST /api/schedules`, `PUT /api/schedules/{id}`, `PUT /api/schedules/{id}/enabled`, dan `DELETE /api/schedules/{id}` mengelola jadwal. `PUT /api/schedules/settings` mengatur penjadwalan Mode Langsung (awal: nonaktif). `POST /api/schedules/release/{device_id}` melepas prioritas manual/jadwal dan mengembalikan otomasi sensor perangkat ke mode otomatis.

Setiap jadwal berisi `name`, waktu lokal Jakarta `HH:MM`, peta satu sampai enam ID perangkat ke status boolean, dan `enabled`. Mode Simulasi menggunakan jam virtual backend; Mode Langsung menggunakan jam Jakarta aktual. Deteksi persilangan waktu mencakup tengah malam dan kecepatan hingga 120×. Perubahan jam manual, jeda, restart, kehilangan MQTT, dan data ruang stale membuat baseline baru; jadwal yang terlewat tidak dikejar. Kunci tanggal dan ID jadwal mencegah eksekusi berulang. Data disimpan secara atomik di `data/runtime/schedules.json` (diabaikan Git).

Prioritas: manual > jadwal > otomasi sensor. Perintah manual menahan perangkat sampai pengguna melepas prioritas. Jadwal menahan otomasi sensor setelah publikasi; hasil setiap perangkat dilacak lewat ack ESP32. Ack gagal melepas penahanan jadwal, sedangkan timeout tetap konservatif dan memerlukan pelepasan eksplisit. AI hanya bertindak atas permintaan pengguna dan menolak konflik prioritas. HTTP publikasi bukan bukti eksekusi.

Mode Simulasi tetap membutuhkan MQTT, telemetri ESP32 v2 yang segar, dan jam virtual yang sedang berjalan. Semua perintah perangkat melewati topik MQTT perangkat yang sudah ada.
