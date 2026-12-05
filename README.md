# ZNB Gallery E-Commerce

Website e-commerce fashion ZNB Gallery dengan frontend React/Vite dan backend FastAPI/SQLAlchemy.

## Struktur proyek

- `frontend/`: website pelanggan dan dashboard admin.
- `backend/app/main.py`: REST API, autentikasi admin, katalog, checkout, order, pembayaran manual, dan pengiriman.
- `backend/tests/`: pengujian otomatis backend.
- `docs/ADMIN_AUTHENTICATION.md`: konfigurasi akun admin.
- `docs/ORDER_MANAGEMENT.md`: alur transaksi dan endpoint pesanan.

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

Atur `ADMIN_USERNAME`, `ADMIN_PASSWORD_HASH`, dan `JWT_SECRET_KEY` di environment lokal. Jangan commit file `.env`, password, hash password, token, atau secret ke GitHub.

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

GitHub Actions workflow di `.github/workflows/ci.yml` menjalankan pengujian backend dan build frontend.

## Fitur yang sudah ada pada branch pengembangan

- Katalog produk publik, pencarian, kategori, dan halaman detail.
- Keranjang dengan pilihan ukuran/warna.
- Checkout yang menyimpan pesanan ke backend dan memvalidasi harga/stok di server.
- Metode COD, transfer manual, dan QRIS manual.
- Nomor pesanan dan halaman pelacakan dengan verifikasi nomor WhatsApp.
- Login admin berbasis JWT dan pengelolaan produk (tambah, edit, hapus).
- Dashboard pesanan, status pembayaran, status pesanan, ekspedisi, nomor resi, dan ongkos kirim.
- Pengembalian stok ketika pesanan yang memenuhi syarat dibatalkan.

## Batasan sebelum produksi

- Payment gateway belum diintegrasikan. Transfer dan QRIS masih perlu diverifikasi manual oleh toko; status paid hanya boleh dicatat setelah dana benar-benar diterima.
- Belum ada API kurir untuk cek ongkir, booking pickup, cetak label, atau tracking otomatis. Nama kurir, resi, dan ongkir saat ini dimasukkan admin.
- COD belum terhubung ke layanan COD ekspedisi.
- Belum ada migrasi database Alembic, idempotency key, pembatasan percobaan login, audit log, atau pengujian beban/konkurensi.
- Token admin saat ini disimpan di localStorage; untuk produksi, pertimbangkan sesi cookie HttpOnly/Secure/SameSite dan mitigasi XSS.
- SQLite merupakan konfigurasi pengembangan. Pilih database persisten terkelola untuk produksi dan buat backup sebelum migrasi.
- Nomor WhatsApp resmi, rekening, akun QRIS, kredensial payment gateway, serta akun ekspedisi milik ZNB Gallery harus dikonfigurasi oleh pemilik toko; jangan menaruh secret di source code.

**Status:** masih dalam pengembangan pada branch `feature/znb-foundation-hardening`. Jangan deploy atau gunakan untuk menerima pembayaran pelanggan sebelum seluruh integrasi, konfigurasi, pengujian, dan pemeriksaan keamanan produksi selesai.
