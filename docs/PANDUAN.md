# Panduan Bahasa Indonesia

Proposal Master AI adalah Claude Skill mandiri untuk membuat proposal, penawaran, surat resmi, dan rencana anggaran biaya (RAB) dalam bentuk berkas Word yang dapat disunting. Claude menulis isinya; skrip Python di komputer menghitung anggaran, menata dokumen, dan memeriksa hasilnya. Tidak diperlukan API key, server, ataupun langganan tambahan. Claude sendiri tetap berjalan di dalam produk Claude.

## Pemasangan

Diperlukan Python 3.10 atau yang lebih baru.

**Linux dan macOS**

```bash
mkdir -p ~/.claude/skills
git clone https://github.com/bomoioi-hub/Proposal.git ~/.claude/skills/proposal-master-ai
cd ~/.claude/skills/proposal-master-ai
python3 -m pip install -r requirements.txt
python3 scripts/self_test.py
```

**Windows (PowerShell)**

```powershell
New-Item -ItemType Directory -Force "$HOME\.claude\skills" | Out-Null
git clone https://github.com/bomoioi-hub/Proposal.git "$HOME\.claude\skills\proposal-master-ai"
cd "$HOME\.claude\skills\proposal-master-ai"
py -m pip install -r requirements.txt
py scripts\self_test.py
```

**Aplikasi Claude (web dan desktop).** Aktifkan eksekusi kode di Settings > Capabilities, lalu unggah ZIP yang berisi folder `proposal-master-ai` pada halaman pengelolaan skill. Rinciannya ada di [INSTALLATION.md](INSTALLATION.md).

LibreOffice bersifat opsional. Jika terpasang, nomor halaman daftar isi langsung terisi dan halaman kosong dapat terdeteksi.

## Cara menggunakan

Sampaikan permintaan dengan bahasa biasa. Sebutkan apa yang ditawarkan, kepada siapa, dan dokumen apa yang dibutuhkan.

> Buat proposal pengembangan aplikasi untuk PT ABC, ditujukan kepada Direktur Utama. Gunakan bahasa Indonesia formal, gaya korporasi profesional, elegan dan persuasif. Nilai proyek Rp150 juta, waktu pengerjaan empat bulan. Sertakan surat pengantar, surat penawaran, dan RAB.

Contoh lain:

- "Buat proposal pengabdian masyarakat tentang literasi digital untuk kelompok tani, 6 bulan, Rp40 juta."
- "Buat surat permohonan audiensi kepada Kepala Dinas Kominfo, nada diplomatis."
- "Gabungkan semua dokumen menjadi satu berkas dan pakai tema Premium Executive."

## Menyimpan identitas dan gaya penulisan

Katakan "Simpan identitas perusahaan saya" beserta nama, alamat, kontak, penandatangan, logo, dan warna. Data disimpan di folder `~/.proposal-master-ai` pada komputer Anda. Penyimpanan dapat dimatikan dengan "Matikan penyimpanan profil".

Untuk gaya penulisan, lampirkan contoh tulisan Anda lalu katakan "Pelajari gaya penulisan ini dan simpan sebagai gaya-direksi". Hanya ciri gayanya yang disimpan, bukan isi dokumennya.

## Sebelum dokumen dikirim

1. Lengkapi semua bagian berwarna kuning, misalnya `[ISI: nomor surat]`. Skill sengaja tidak mengarang nomor surat, nama, alamat, atau rujukan.
2. Periksa catatan di bawah RAB: apakah harga masih estimasi, dan bagaimana perlakuan pajaknya.
3. Setelah menyunting di Word, tekan Ctrl+A lalu F9 untuk memperbarui daftar isi.
4. Mintalah pendapat ahli untuk urusan pajak, hukum, dan investasi.

## Tentang PPN

Kalkulator mendukung tarif 12% dengan dasar pengenaan 11/12 (setara 11%), sesuai PMK 131/2024 dan PMK 11/2025 untuk barang dan jasa yang tidak tergolong mewah. Pajak tidak ditambahkan secara otomatis, karena bergantung pada status PKP penyedia dan jenis transaksinya.

## Jika terjadi masalah

Lihat [TROUBLESHOOTING.md](TROUBLESHOOTING.md), atau jalankan `python scripts/self_test.py`.
