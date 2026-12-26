# Ringkasan Eksekutif

Kami mengusulkan pengembangan aplikasi operasional terpadu bagi {{client.name}}. Aplikasi ini menyatukan pencatatan permintaan kerja, alur persetujuan, pemantauan pelaksanaan, dan laporan pimpinan dalam satu sistem.

> **Keputusan yang diminta.** Persetujuan atas pekerjaan senilai {{budget.total}} dengan waktu pelaksanaan empat bulan, dan penunjukan satu pemilik proses dari pihak {{client.name}}.

Pekerjaan dibagi menjadi tahap yang hasilnya dapat diperiksa. Pembayaran mengikuti persetujuan atas hasil itu, sehingga {{client.name}} memegang kendali pada setiap tahap dan dapat menghentikan atau menyesuaikan arah sebelum biaya berikutnya timbul.

# Latar Belakang

Perusahaan yang bertumbuh biasanya menambah formulir, lembar kerja, dan grup percakapan untuk menangani pekerjaan baru. Cara ini cepat pada awalnya. Setelah jumlah bagian yang terlibat bertambah, informasi yang sama mulai tercatat di beberapa tempat dan tidak selalu sesuai.

Proposal ini berangkat dari keadaan tersebut. Karena belum ada kajian langsung di {{client.name}}, uraian mengenai kondisi saat ini kami perlakukan sebagai asumsi yang akan diuji pada bulan pertama.

> **Asumsi yang perlu dikonfirmasi.** Proses permintaan dan persetujuan masih melibatkan dokumen terpisah; laporan pimpinan disusun secara manual; belum ada sistem tunggal yang menjadi rujukan.

# Permasalahan dan Kebutuhan

Tiga hal berikut menjadi dasar rancangan kami.

| Gejala | Akibat bagi perusahaan | Kebutuhan |
|---|---|---|
| Permintaan dicatat di banyak tempat | Pekerjaan terlewat atau dikerjakan dua kali | Satu pintu pencatatan dengan nomor unik |
| Persetujuan menunggu pertemuan atau pesan pribadi | Waktu tunggu sulit diukur | Alur persetujuan berjenjang dengan jejak waktu |
| Laporan disusun ulang setiap periode | Pimpinan melihat keadaan yang sudah lewat | Dasbor yang membaca data langsung dari proses |

# Solusi yang Diusulkan

Kami mengusulkan aplikasi berbasis web yang dapat dibuka dari komputer maupun ponsel. Setiap permintaan masuk melalui formulir yang sama, mengikuti alur persetujuan sesuai kewenangan, lalu tampil di dasbor hingga dinyatakan selesai.

## Fitur utama

| Fitur | Pengguna | Nilai |
|---|---|---|
| Formulir permintaan kerja | Seluruh bagian | Data lengkap sejak awal, tidak perlu ditanyakan ulang |
| Persetujuan berjenjang | Kepala bagian dan direksi | Keputusan tercatat beserta waktu dan alasannya |
| Pemantauan pekerjaan | Pelaksana dan pengawas | Status dan tenggat terlihat oleh semua pihak terkait |
| Dasbor pimpinan | Direksi | Ringkasan beban kerja dan keterlambatan |
| Pengelolaan pengguna dan peran | Administrator | Akses sesuai kewenangan |

## Arsitektur dan teknologi

Sistem dibangun dalam tiga lapis: antarmuka web, layanan aplikasi, dan basis data relasional. Pemisahan ini memudahkan penambahan modul tanpa mengubah bagian lain. Pilihan perangkat lunak akhir ditetapkan pada tahap rancangan, dengan mengutamakan teknologi sumber terbuka agar {{client.name}} tidak terikat pada satu pemasok.

Data dilindungi melalui sambungan terenkripsi, pembatasan akses menurut peran, pencatatan aktivitas, dan pencadangan berkala.

# Ruang Lingkup Pekerjaan

Batas pekerjaan kami nyatakan sejak awal agar tidak menimbulkan tafsir yang berbeda.

| Termasuk | Tidak termasuk |
|---|---|
| Analisis proses pada bagian yang disepakati | Perubahan struktur organisasi |
| Lima fitur utama pada bagian sebelumnya | Aplikasi ponsel yang dipasang melalui toko aplikasi |
| Migrasi data awal dari satu format yang disepakati | Pembersihan data lama secara menyeluruh |
| Pelatihan dua sesi | Pengadaan komputer dan jaringan |

{{client.name}} diharapkan menyediakan satu pemilik proses, contoh dokumen yang dipakai saat ini, serta tanggapan atas hasil kerja paling lambat lima hari kerja.

# Hasil Pekerjaan

| Hasil | Bentuk | Ukuran penerimaan |
|---|---|---|
| Dokumen kebutuhan | Berkas Word | Disetujui pemilik proses |
| Rancangan antarmuka | Purwarupa yang dapat diklik | Disetujui perwakilan pengguna |
| Aplikasi | Sistem di server produksi | Seluruh skenario uji terima lulus |
| Kode sumber | Repositori | Dapat dibangun ulang oleh tim {{client.name}} |
| Panduan dan pelatihan | Dokumen dan dua sesi | Administrator mampu mengelola pengguna sendiri |

# Metodologi dan Jadwal

Pengembangan berjalan bertahap dengan peninjauan setiap dua minggu. Pada setiap peninjauan, pengguna mencoba fitur yang sudah selesai dan memberi masukan sebelum tim melanjutkan.

{{timeline}}

Keterlambatan paling sering terjadi ketika keputusan atas rancangan tertunda. Oleh karena itu, persetujuan rancangan pada bulan kedua menjadi tonggak yang menentukan jadwal selanjutnya.

# Pengujian dan Serah Terima

Pengujian dilakukan pada tiga tingkat: pengujian fungsi oleh tim pengembang, pengujian menyeluruh oleh penguji mutu, dan uji terima oleh pengguna {{client.name}}. Aplikasi diluncurkan setelah tidak ada lagi temuan yang menghambat pekerjaan utama.

# Rencana Anggaran Biaya

Nilai pekerjaan adalah {{budget.total}}. Bagian terbesar dialokasikan untuk tenaga pengembang karena mutu aplikasi terutama ditentukan pada tahap tersebut.

{{budget}}

Pembayaran dibagi ke dalam empat termin:

{{payment_terms}}

# Risiko dan Mitigasi

| Risiko | Dampak | Mitigasi | Penanggung jawab |
|---|---|---|---|
| Kebutuhan berubah di tengah jalan | Biaya dan waktu bertambah | Permintaan perubahan tertulis disertai dampaknya | Kedua pihak |
| Data lama tidak seragam | Migrasi tertunda | Pemeriksaan contoh data pada bulan pertama | Penyedia |
| Pengguna enggan beralih | Sistem tidak terpakai | Pelibatan pengguna sejak purwarupa | Klien |
| Persetujuan rancangan terlambat | Peluncuran mundur | Tenggat tanggapan lima hari kerja | Klien |

# Garansi dan Dukungan

Kami memperbaiki kesalahan fungsi tanpa biaya selama masa garansi [ISI: lama masa garansi]. Penambahan fitur dan perubahan proses berada di luar garansi dan dihitung terpisah.

# Penutup dan Langkah Berikutnya

Langkah pertama adalah pertemuan 45 menit untuk mencocokkan asumsi dalam proposal ini dengan kondisi di {{client.name}}. Setelah pertemuan itu, kami menyerahkan ruang lingkup akhir dan rancangan kontrak untuk ditinjau.
