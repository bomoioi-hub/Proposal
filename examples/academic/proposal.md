# Pendahuluan

## Latar belakang

Penyusun peraturan daerah perlu memastikan bahwa rancangan norma tidak bertentangan dengan peraturan yang lebih tinggi dan tidak mengulang peraturan yang sudah berlaku. Pemeriksaan ini umumnya dilakukan dengan membaca dan membandingkan naskah satu per satu. Ketika jumlah peraturan yang relevan besar, risiko terlewatnya pasal yang berkaitan ikut bertambah.

Model bahasa besar menawarkan cara untuk menemukan pasal yang bermakna serupa walaupun kata yang dipakai berbeda. Namun, keluaran model dapat keliru, tidak konsisten, atau memihak pada pola yang dominan di data latih. Oleh karena itu, penelitian ini menempatkan model sebagai alat bantu pencarian dan penilaian awal, sedangkan keputusan tetap berada pada perancang peraturan.

## Rumusan masalah

1. Seberapa tepat model bahasa besar menemukan pasangan pasal yang tumpang tindih atau bertentangan dibandingkan dengan penilaian ahli hukum?
2. Bagaimana ketepatan tersebut berbeda menurut bidang urusan dan jenis konflik?
3. Bias apa yang muncul dalam penilaian model, dan bagaimana cara menguranginya?

## Tujuan

Penelitian ini bertujuan menghasilkan korpus pasangan pasal beranotasi, metode deteksi yang dapat diuji ulang, serta audit bias atas keluaran model.

# Tinjauan Pustaka

Bab ini akan membahas tiga kelompok literatur: pemeriksaan konsistensi peraturan, penerapan model bahasa pada teks hukum, dan evaluasi bias pada sistem kecerdasan buatan. Setiap rujukan akan diperiksa langsung ke sumbernya sebelum dicantumkan.

> [ISI: rujukan yang sudah diverifikasi peneliti, format APA edisi ke-7]

# Metode Penelitian

## Rancangan

Penelitian menggunakan rancangan eksperimen komputasional dengan penilaian ahli sebagai pembanding. Tiga pendekatan diuji pada data yang sama.

| Pendekatan | Cara kerja | Fungsi dalam penelitian |
|---|---|---|
| Pencarian kata kunci | Kesamaan istilah | Garis dasar |
| Pencarian semantik | Kesamaan makna antarvektor | Penyaring calon pasangan |
| Model bahasa besar dengan rujukan | Penilaian pasangan disertai kutipan pasal | Metode yang diusulkan |

## Data dan anotasi

Korpus disusun dari peraturan yang tersedia untuk umum. Dua ahli menilai setiap pasangan pasal secara terpisah ke dalam empat kategori: selaras, mengulang, tumpang tindih, dan bertentangan. Kesepakatan antarpenilai diukur dengan kappa Cohen, dan perbedaan penilaian diselesaikan oleh ahli ketiga.

## Analisis

Kinerja dilaporkan melalui presisi, perolehan, dan skor F1 untuk setiap kategori. Audit bias membandingkan tingkat kesalahan antarbidang urusan dan antartingkat peraturan. Keluaran tanpa kutipan pasal yang dapat ditelusuri dihitung sebagai kesalahan.

# Luaran dan Dampak

| Luaran | Indikator | Target |
|---|---|---|
| Korpus beranotasi | Pasangan pasal yang dinilai ahli | 300 pasangan |
| Artikel ilmiah | Naskah dikirim ke jurnal bereputasi | 1 naskah |
| Purwarupa | Dapat dijalankan ulang dari repositori | 1 purwarupa |

# Biaya dan Jadwal

## Rencana anggaran

Kebutuhan dana penelitian diperkirakan sebesar {{budget.total}}.

{{budget}}

## Jadwal

{{timeline}}

# Daftar Pustaka {-}

[ISI: daftar pustaka dari rujukan yang sudah diverifikasi]
