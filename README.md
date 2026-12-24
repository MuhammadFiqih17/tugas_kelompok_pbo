# tugas_kelompok_pbo
# Helpdesk Pengaduan Fasilitas Kampus

## Kebutuhan
Python 3.10+, MySQL 8 (atau MySQL/MariaDB dari XAMPP), dan internet (Bootstrap dari CDN).

## Instalasi
1. Ekstrak ZIP, buka terminal di folder `helpdesk_kampus`.
2. Buat virtual environment:
   - Windows: `python -m venv venv` lalu `venv\Scripts\activate`
   - Mac/Linux: `python3 -m venv venv` lalu `source venv/bin/activate`
3. `pip install -r requirements.txt`
4. Nyalakan MySQL, lalu impor database:
   - `mysql -u root -p` kemudian `source database.sql;`
   - atau phpMyAdmin: menu Import, pilih `database.sql`
5. Sesuaikan user/password MySQL di `config.py`.
6. `python app.py`, lalu buka http://127.0.0.1:5000

## Akun admin pengujian
Email `admin@kampus.ac.id`, password `Admin123!`.
Akun mahasiswa dibuat lewat halaman Registrasi.

## Alur kode (untuk presentasi)
- `app.py`: route, validasi, hak akses (`wajib_login`), dan query (`query`).
- `templates/`: tampilan Jinja2; file berawalan `_` dipakai bersama.
- `database.sql`: tabel dan relasi (users -> pengaduan <- kategori).
- Keamanan: password di-hash, query berparameter, token CSRF, session, validasi upload.

## Uji coba sebelum presentasi
1. Daftar dua mahasiswa, kirim pengaduan dengan dan tanpa foto.
2. Pastikan mahasiswa kedua mendapat "Not Found" saat membuka URL detail milik mahasiswa pertama.
3. Login admin: ubah status, beri tanggapan, kelola kategori dan mahasiswa, hapus pengaduan.
