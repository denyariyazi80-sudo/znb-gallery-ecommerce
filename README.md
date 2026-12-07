# ZNB Gallery E-Commerce

Website e-commerce fashion ZNB Gallery dengan frontend React/Vite dan backend FastAPI/SQLAlchemy.

## Struktur proyek

- `frontend/`: website pelanggan dan dashboard admin.
- `backend/app/main.py`: REST API, autentikasi admin/pelanggan, katalog, checkout, order, Midtrans Snap, dan pengiriman.
- `backend/tests/`: pengujian otomatis backend.
- `docs/ADMIN_AUTHENTICATION.md`: konfigurasi akun admin.
- `docs/ORDER_MANAGEMENT.md`: alur transaksi dan endpoint pesanan.
- `docs/DATABASE_OPERATIONS.md`: migrasi, database persisten, dan backup.
- `docs/DEPLOYMENT.md`: panduan Vercel, container backend, environment secrets, migrasi, dan checklist go-live.
- `docs/PAYMENT_SHIPPING_INTEGRATION.md`: rancangan integrasi payment gateway, ekspedisi, dan COD.
- `backend/migrations/`: versi skema database Alembic.

## Deployment

Lihat `docs/DEPLOYMENT.md` untuk konfigurasi Vercel frontend, Docker backend, PostgreSQL persisten, environment secrets, dan checklist aktivasi provider. Deployment produksi belum dilakukan dari repository ini.

## Menjalankan backend secara lokal

Gunakan Python 3.12 atau versi kompatibel.

```bash
cd backend
python -m venv .venv
# Windows PowerShell: .venv\\Scripts\\Activate.ps1
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
python scripts/generate_admin_hash.py
uvicorn app.main:app --reload
```

Atur `ADMIN_USERNAME`, `ADMIN_PASSWORD_HASH`, dan `JWT_SECRET_KEY` di environment lokal. Jangan commit file `.env`, password, hash password, token, atau secret ke GitHub. `AUTO_CREATE_TABLES=true` hanya untuk kemudahan pengembangan lokal.

## Menjalankan frontend secara lokal

```bash
cd frontend
npm install
cp .env.example .env
npm run dev
```

Atur `VITE_API_BASE_URL` agar menunjuk ke alamat backend yang sedang digunakan. Frontend berjalan pada port Vite default dan backend pada port 8000.

## Pengujian

```bash
cd backend
pytest -q
```

```bash
cd frontend
npm run build
```

GitHub Actions workflow di `.github/workflows/ci.yml` menjalankan migrasi database kosong, pengujian backend, dan build frontend. Untuk membuat database baru yang dikelola Alembic, jalankan `AUTO_CREATE_TABLES=false alembic upgrade head` dari folder `backend`.

## Fitur yang sudah ada pada branch pengembangan

- Health check `/health` dan database readiness probe `/ready`, dengan security headers dasar pada respons API.
- Katalog produk publik, pencarian, kategori, dan halaman detail.
- Varian produk berbasis SKU untuk kombinasi ukuran/warna, stok terpisah per varian, harga khusus varian, dan reservasi stok atomik saat checkout.
- Keranjang dengan pilihan ukuran/warna.
- Checkout yang menyimpan pesanan ke backend dan memvalidasi harga/stok di server.
- Metode COD, transfer manual, QRIS manual dengan instruksi rekening/QRIS yang dapat dikonfigurasi, dan Midtrans Snap untuk pembayaran online (QRIS/VA/e-wallet yang aktif di akun merchant).
- Nomor pesanan dan halaman pelacakan dengan verifikasi nomor WhatsApp.
- Riwayat pesanan untuk pelanggan yang login; checkout guest tetap didukung.
- Midtrans Snap payment session, penyimpanan URL pembayaran, dan webhook dengan verifikasi signature serta validasi nominal.
- Registrasi dan login pelanggan berbasis username/password dengan password hash dan JWT.
- Profil pelanggan dan saldo serta riwayat poin loyalitas.
- Game Center: daily check-in, bank pertanyaan Fashion Quiz yang berganti harian dan divalidasi server, serta lucky spin; batas satu kali per game per hari memakai kalender Asia/Jakarta.
- Penukaran kode reward diklaim secara atomik saat checkout agar satu kode tidak dapat digunakan oleh dua pesanan; kode kembali aktif jika pesanan dibatalkan.
- Validasi stok di frontend membantu mencegah penambahan produk/SKU habis ke keranjang; backend tetap menjadi sumber validasi stok akhir saat checkout.
- Admin dapat mengatur reward berdasarkan biaya poin, nilai diskon, stok, dan status aktif.
- Penukaran poin menghasilkan kode kupon unik yang dapat digunakan satu kali saat checkout; kupon dipulihkan jika pesanan dibatalkan.
- Login admin berbasis JWT dan pengelolaan produk (tambah, edit, hapus).
- Ringkasan inventori admin dengan total unit stok dan peringatan stok minimum per SKU.
- Audit pergerakan stok untuk stok awal, penjualan, pembatalan pesanan, restock, dan koreksi manual.
- Audit pergerakan stok untuk penjualan, pembatalan pesanan, restock, dan penyesuaian; riwayat dapat difilter per produk/SKU dan perubahan stok admin dilindungi idempotency key.
- Dashboard pesanan, status pembayaran, status pesanan, ekspedisi, nomor resi, dan ongkos kirim.
- Laporan penjualan admin: pendapatan lunas, pendapatan produk, ongkir, diskon, rata-rata nilai pesanan, metode pembayaran, tren harian, dan produk terlaris.
- Biteship Rates API untuk cek ongkir berdasarkan kode pos, pemilihan layanan, dan filter kurir COD.
- Booking pengiriman Biteship dari dashboard admin serta webhook status, waybill, dan penyesuaian ongkir dengan header secret dan deduplikasi delivery ID.
- Pengembalian stok ketika pesanan yang memenuhi syarat dibatalkan.

## Catatan akun pelanggan dan Game Center

- Registrasi pelanggan membutuhkan `JWT_SECRET_KEY` yang kuat di environment backend; gunakan secret yang sama untuk proses autentikasi admin dan pelanggan.
- Username pelanggan unik dan dinormalisasi menjadi huruf kecil. Password minimal 8 karakter dan disimpan sebagai hash Argon2.
- Nilai tukar poin dan nominal diskon tidak dipatok sepihak: administrator mengaturnya melalui panel Member Rewards sebelum reward ditampilkan ke pelanggan.
- Checkout dapat dilakukan sebagai guest maupun pelanggan login; pesanan pelanggan login dihubungkan ke akun dan ditampilkan di riwayat.

## Batasan sebelum produksi

- Integrasi source code Midtrans Snap sudah tersedia. Pembayaran online belum live sampai `MIDTRANS_SERVER_KEY`, mode sandbox/production, metode pembayaran merchant, dan URL webhook/redirect dikonfigurasi serta diuji.
- Integrasi source code Biteship untuk rate quotes, booking order, COD service filter, dan webhook tracking sudah tersedia. Aktivasi Order API dan pengujian sandbox/live dengan akun ZNB Gallery masih diperlukan.
- Cetak label/airway bill otomatis belum ditambahkan; admin dapat menggunakan data order dan waybill dari Biteship.
- Migrasi Alembic sampai `0011_inventory_movements` mencakup audit pergerakan stok, akun pelanggan, transaksi poin, aktivitas game, relasi pesanan, dan sesi pembayaran. Migrasi database produksi tetap harus diuji dan dijalankan secara terkontrol; backup dan uji pemulihan wajib dilakukan.
- Token admin saat ini disimpan di localStorage; untuk produksi, pertimbangkan sesi cookie HttpOnly/Secure/SameSite dan mitigasi XSS.
- SQLite hanya untuk pengembangan. Backend sudah menyiapkan driver PostgreSQL; produksi tetap memerlukan database persisten terkelola, backup otomatis, dan uji pemulihan.
- Nomor WhatsApp resmi, rekening, akun QRIS, kredensial payment gateway, serta akun ekspedisi milik ZNB Gallery harus dikonfigurasi oleh pemilik toko; jangan menaruh secret di source code.

**Status:** masih dalam pengembangan pada branch `feature/znb-foundation-hardening`. Jangan deploy atau gunakan untuk menerima pembayaran pelanggan sebelum seluruh integrasi, konfigurasi, pengujian, dan pemeriksaan keamanan produksi selesai.
