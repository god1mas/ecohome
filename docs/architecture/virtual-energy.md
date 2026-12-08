# Pemisahan energi Live dan Simulasi

Ledger v1 Live (`data/runtime/energy-hourly.csv`) tetap menghitung selang waktu nyata berdasarkan timestamp penerimaan backend. Telemetri ESP32 v2 dengan `sensor_mode=simulation` tidak pernah masuk ke ledger tersebut. Daya Live saat ini juga mengabaikan sampel simulasi.

Ledger virtual baru (`data/runtime/virtual-energy-hourly.csv`) hanya menerima telemetri valid ESP32 v2 yang Mode Simulasi tiga ruangnya terkonfirmasi, MQTT tersambung, dan jam virtual sedang berjalan. Dua sampel berurutan dengan status perangkat ON yang sama dan urutan ESP32 benar membentuk interval. Rumusnya `kWh = watt × detik_virtual / 3,600,000`. Dengan 120×, lima detik nyata yang diketahui dapat menghasilkan sekitar 600 detik virtual. Perubahan status, duplikasi, jeda, perubahan kecepatan, lompatan jam, kehilangan koneksi, mode berbeda, dan celah restart tidak dihitung. Catatan disimpan atomik, dengan batas 336 bucket jam terbaru; tidak ada pengisian nol buatan.

`GET /api/energy/virtual?period=hourly|daily&limit=1..336` mengembalikan ringkasan, rincian, riwayat, dan snapshot jam. Tanggal hari virtual digunakan untuk ringkasan, termasuk saat koneksi terputus. Tarif simulasi bersama berasal dari pengaturan energi yang sudah ada; ini bukan tarif resmi PLN. Angka energi adalah estimasi, bukan pengukuran listrik.

UI Energi hanya menampilkan Analitik Energi Simulasi dari ledger virtual. Berkas dan endpoint ledger Live v1 tetap ada untuk kompatibilitas/arsip, tetapi tidak muncul sebagai tab normal dan tidak dicampur dengan riwayat virtual. AI membaca sensor efektif dari telemetri ESP32 dan tetap membutuhkan tindakan pengguna untuk perintah MQTT.
