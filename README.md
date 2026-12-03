# RainForecast Indonesia 5 — Web Server Edition

Aplikasi eksplorasi data prediksi presipitasi Open-Meteo. Antarmuka peta interaktif dengan server HTTP lokal dan gateway API same-origin. Versi ini menggantikan versi HTML mandiri V1–V4. **Jangan buka index.html langsung.**

## Mulai (Windows)

1. Ekstrak seluruh ZIP ke satu folder.
2. Pastikan Python 3.10+ tersedia. Jika belum: https://www.python.org/downloads/windows/ (centang Add Python to PATH ketika memasang). Runtime tidak membutuhkan pip atau pustaka tambahan.
3. Klik dua kali `START_WINDOWS.bat`. Browser membuka `http://127.0.0.1:8765/`. Biarkan jendela terminal tetap terbuka selama menggunakan aplikasi.
4. Pilih model, tanggal melalui kalender, jam melalui dropdown, interval, dan zona waktu. Peta otomatis meminta data area aktif. Pilih sel lalu unduh CSV/XLSX/GeoJSON. Klik `⌂` untuk overview Indonesia, `◎` untuk fokus grid, `Cek API` untuk diagnosis dan `Ulangi` untuk memuat ulang.
5. Jika perlu menguji koneksi tanpa browser, klik `CHECK_API_WINDOWS.bat`. Ini memanggil API sungguhan untuk GFS, bukan fixture. Dari terminal, `python check_api.py --all` memeriksa seluruh model dalam daftar (menggunakan kuota API).

Mac/Linux: `python3 server.py --open` dari folder aplikasi. Docker: `docker compose up --build` lalu buka URL lokal tersebut. Gunakan `--port 8766` jika 8765 dipakai program lain.

## Tanggal, waktu, dan nilai

- Mode Auto memilih arsip prediksi untuk periode yang seluruhnya lampau dan Forecast API untuk periode yang masih mencakup masa depan. Arsip tidak berarti pengamatan atau reanalisis.
- Pilih tanggal awal dan akhir dengan kalender dan jam bulat. Akhir adalah batas eksklusif dari periode akumulasi. Misalnya hujan harian 3 Desember WIB = 3 Desember 00:00 sampai 4 Desember 00:00 WIB. Tombol Kemarin/Hari ini/Besok memilih satu hari kalender.
- Pilih 1, 3, 6, 12, atau 24 jam. Sisa rentang yang tidak habis dibagi interval menjadi interval parsial dan durasinya dicatat; tidak ada penambahan periode diam-diam. Timeline, peta, grafik dan ekspor memakai interval yang sama.
- API `precipitation` berarti total presipitasi (termasuk salju), mm, satu jam sebelum timestamp. Agregasi mengambil jam setelah awal sampai termasuk timestamp akhir; tidak mengisi nilai kosong dengan nol. API dapat menginterpolasi nilai jam-jaman dari keluaran asli yang lebih jarang. Nilai bukan hasil kalibrasi terhadap pos hujan.
- Tanggal lampau dan mendatang dibatasi cakupan arsip/horizon sumber. Permintaan dibatasi 31 hari (arsip) atau 16 hari (forecast/run), dan horizon rujukan model mungkin lebih pendek. Split permintaan panjang. Mode single run harus memasukkan inisialisasi UTC yang tersedia. Forecast/arsip kontinu tidak dianggap satu model run.

## Grid dan peta

- Utamakan `bounding_box` untuk memperoleh pusat grid yang disediakan API. Pusat aktual dari respons menentukan identitas grid. Apabila provider menolak bounding box dengan HTTP 4xx (selain kuota), gateway melakukan ekstraksi titik untuk **model yang sama**, `cell_selection=nearest`, dan satu `elevation=nan` per koordinat. Pusat aktual dan koordinat permintaan tercatat pada ekspor.
- GFS 0.25°, IFS 0.25°, AIFS 0.25°, IFS HRES, ICON, GEM, GSM, UKMO, ARPEGE, GRAPES, AIGFS dan ACCESS-G tersedia sebagai konfigurasi model. Ketersediaan live, parameter dan arsip harus diverifikasi dari komputer berinternet. Kode model merujuk pada source/controller Open-Meteo. Tidak mengganti model yang gagal dengan model lain.
- Batas poligon visual menggunakan ukuran resolusi rujukan atau midpoint O1280 bila pusat API cocok dengan grid Gaussian. Untuk model tak beraturan atau data distributor yang berbeda dari geometri asli, batas adalah pendekatan, bukan native GRIB2/NetCDF. Jangan menggunakan poligon ini sebagai bukti geometri native atau untuk pembobotan luas yang presisi.
- Zoom tidak mengubah ukuran geografis sel, pusat atau ID grid yang sudah diterima. Pada overview Indonesia hanya area yang dimuat yang berwarna. Area aktif ditargetkan sekitar 11×11 sel sesuai resolusi rujukan; jumlah pusat aktual dapat berbeda. Seluruh wilayah Indonesia resolusi asli serentak belum tersedia. Klik lokasi/geser peta untuk memuat area lain. Basemap geografis GSHHG tertanam; OpenStreetMap online opsional. Angka per sel terlihat ketika cukup ruang pada layar. Abu-abu = NoData; tanpa overlay = belum dimuat.
- Unduhan GeoJSON menggunakan batas visual pendekatan, bukan poligon native. Unduhan memuat koordinat aktual dan metadata sumber. XLSX memiliki lembar data dan metadata. CSV menggunakan UTF-8 BOM.

## Backend dan koneksi

Browser hanya mengakses `/api/forecast` pada origin yang sama. Backend menggunakan HTTPS ke host Open-Meteo yang di-allowlist, melakukan validasi input/model/rentang, timeout, retry terbatas untuk kegagalan sementara, diagnosis DNS/HTTP/kuota, cache SQLite dan batas permintaan. Respons 400/429/503 tidak diubah menjadi angka hujan. API key opsional disimpan pada environment `OPEN_METEO_API_KEY`, tidak dikirim ke browser. Batas lokal default 6000 estimasi lokasi berbobot per hari UTC (`RAIN_DAILY_POINT_LIMIT`). Ini bukan pengukur resmi kuota upstream. Cache bersifat per instalasi; data prakiraan 10 menit, arsip 24 jam. Perubahan model/tanggal menghapus tampilan lama. Untuk mengakses banyak pengguna secara bersamaan perlu kapasitas, rate limit, monitoring dan lisensi provider tambahan.

`Cek API` memeriksa backend dan melakukan permintaan aktual satu titik pada periode/model aktif (respons mungkin dari cache backend). Untuk tes tanpa cache gunakan `check_api.py`. Jika hasil DNS gagal, periksa koneksi server, DNS dan firewall. Jika timeout/TLS, periksa akses HTTPS. Jika 429, tunggu kuota pulih atau gunakan API berlisensi. Jika respons kosong, pilih periode yang tersedia. Jika browser tidak dapat mencapai server, jalankan START_WINDOWS.bat kembali. Jangan menonaktifkan keamanan browser atau menggunakan proxy CORS publik.

## Membagikan URL web

Paket berisi `Dockerfile`, `compose.yaml`, `render.yaml` sebagai konfigurasi awal deployment. Untuk hosting publik, buat repositori berisi file paket, hubungkan ke penyedia hosting Docker (misalnya Render) dan jalankan image. Gunakan HTTPS, pastikan variabel HOST=0.0.0.0 dan PORT dari platform; health endpoint `/api/health`. Atur volume persisten untuk `/cache` jika platform mendukung, dan atur `OPEN_METEO_API_KEY` jika memakai layanan berlisensi. Uji `Cek API` dari URL hosting sebelum membagikan. Aplikasi lokal tidak memiliki URL publik; tidak ada akun hosting atau kredensial yang dipakai pada pengembangan ini. Konfigurasi Render adalah contoh, belum diuji melalui deployment. Server standar Python sesuai penggunaan lokal/pilot, belum diaudit untuk beban produksi besar; gunakan reverse proxy, pembatasan akses/kuota, observability dan deployment yang sesuai untuk layanan publik. Free API Open-Meteo untuk penggunaan nonkomersial dengan batas dan tanpa jaminan uptime. Periksa ketentuan terbaru.

## Pengujian dan status

`test_system.py` menguji frontend melalui browser dan server HTTP lokal dengan fixture respons upstream terkontrol. Tes memerlukan `pip install playwright openpyxl` dan Chromium (path di test dapat disesuaikan). Fixture tidak dipakai oleh `server.py` produksi. Dalam lingkungan pengembangan ini browser dibatasi akses localhost, sehingga tes browser meneruskan request terintersep ke server HTTP nyata melalui urllib. Uji integrasi lulus. `check_api.py` dilakukan tanpa fixture; hasil DNS gagal pada lingkungan pengembangan. Oleh karena itu **API produksi belum terverifikasi dan aplikasi belum dipublikasikan**. Lihat `TEST_RESULTS.txt`.

## Sumber dan atribusi

- Open-Meteo, data CC BY 4.0, layanan API sesuai ketentuan: https://open-meteo.com/en/terms dan https://open-meteo.com/en/pricing
- Forecast API: https://open-meteo.com/en/docs
- Historical Forecast API: https://open-meteo.com/en/docs/historical-forecast-api
- Single Runs API: https://open-meteo.com/en/docs/single-runs-api
- Kode model: https://github.com/open-meteo/open-meteo/blob/main/Sources/App/Controllers/ForecastapiController.swift
- Peta: GSHHG/GMT dan OpenStreetMap (https://www.openstreetmap.org/copyright); lisensi geografi tertanam di folder `licenses`.
- Grid O1280: https://confluence.ecmwf.int/spaces/FCST/pages/47300374/Introducing%2Bthe%2Boctahedral%2Breduced%2BGaussian%2Bgrid

Aplikasi bukan pengganti peringatan resmi BMKG. Data prediksi mengandung ketidakpastian.