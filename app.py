import os, re, secrets, uuid
from functools import wraps

import mysql.connector
from flask import (Flask, abort, flash, g, redirect, render_template, request,
                   send_from_directory, session, url_for)
from werkzeug.security import check_password_hash, generate_password_hash

from config import Config

app = Flask(__name__)
app.config.from_object(Config)
os.makedirs(Config.UPLOAD_FOLDER, exist_ok=True)

STATUS = ["Menunggu", "Diproses", "Selesai", "Ditolak"]


# ---------- Database ----------
def query(sql, args=(), one=False):
    """SELECT mengembalikan data; perintah lain disimpan (commit).
    Nilai dikirim terpisah lewat %s sehingga aman dari SQL Injection."""
    conn = mysql.connector.connect(**Config.DB)
    try:
        cur = conn.cursor(dictionary=True, buffered=True)
        cur.execute(sql, args)
        if cur.with_rows:
            return cur.fetchone() if one else cur.fetchall()
        conn.commit()
        return cur.lastrowid
    finally:
        conn.close()


# ---------- Keamanan ----------
def csrf_token():
    if "csrf" not in session:
        session["csrf"] = secrets.token_hex(16)
    return session["csrf"]


app.jinja_env.globals["csrf_token"] = csrf_token


@app.before_request
def sebelum_request():
    if request.endpoint == "static":
        return
    if request.method == "POST" and request.form.get("csrf") != session.get("csrf", ""):
        abort(400)
    g.user = None
    if "user_id" in session:
        g.user = query("SELECT * FROM users WHERE id=%s", (session["user_id"],), one=True)


def wajib_login(role=None):
    def decorator(f):
        @wraps(f)
        def wrapper(*args, **kwargs):
            if not g.user:
                flash("Silakan login terlebih dahulu.", "warning")
                return redirect(url_for("login"))
            if role and g.user["role"] != role:
                abort(403)
            return f(*args, **kwargs)
        return wrapper
    return decorator


# ---------- Validasi ----------
def isian(nama):
    return request.form.get(nama, "").strip()


def cek_identitas(nama, nim, email):
    if not 3 <= len(nama) <= 100:
        return "Nama harus 3-100 karakter."
    if not re.fullmatch(r"[A-Za-z0-9]{5,20}", nim):
        return "NIM harus 5-20 karakter, hanya huruf dan angka."
    if len(email) > 120 or not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
        return "Format email tidak valid."


def hash_password(pw):
    return generate_password_hash(pw, method="pbkdf2:sha256")


def simpan_foto(file):
    """Mengembalikan (nama_file, pesan_error)."""
    if not file or not file.filename:
        return None, None
    ext = file.filename.rsplit(".", 1)[-1].lower()
    awal = file.stream.read(12)
    file.stream.seek(0)
    cocok = {
        "jpg": awal.startswith(b"\xff\xd8\xff"),
        "jpeg": awal.startswith(b"\xff\xd8\xff"),
        "png": awal.startswith(b"\x89PNG\r\n\x1a\n"),
        "webp": awal[:4] == b"RIFF" and awal[8:] == b"WEBP",
    }
    if not cocok.get(ext):
        return None, "Foto harus berupa gambar JPG, PNG, atau WEBP yang valid."
    nama = f"{uuid.uuid4().hex}.{ext}"
    file.save(os.path.join(Config.UPLOAD_FOLDER, nama))
    return nama, None


def hapus_foto(nama):
    if nama:
        path = os.path.join(Config.UPLOAD_FOLDER, nama)
        if os.path.exists(path):
            os.remove(path)


# ---------- Autentikasi ----------
@app.route("/")
def index():
    return redirect(url_for("dashboard" if g.user else "login"))


@app.route("/login", methods=["GET", "POST"])
def login():
    if g.user:
        return redirect(url_for("dashboard"))
    if request.method == "POST":
        user = query("SELECT * FROM users WHERE email=%s", (isian("email").lower(),), one=True)
        if user and check_password_hash(user["password"], request.form.get("password", "")):
            session.clear()
            session["user_id"] = user["id"]
            flash("Login berhasil.", "success")
            return redirect(url_for("dashboard"))
        flash("Email atau password salah.", "danger")
    return render_template("auth/login.html")


@app.route("/daftar", methods=["GET", "POST"])
def daftar():
    if g.user:
        return redirect(url_for("dashboard"))
    if request.method == "POST":
        nama, nim, email = isian("nama"), isian("nim"), isian("email").lower()
        pw = request.form.get("password", "")
        error = cek_identitas(nama, nim, email)
        if not error and len(pw) < 8:
            error = "Password minimal 8 karakter."
        if not error and pw != request.form.get("konfirmasi"):
            error = "Konfirmasi password tidak sama."
        if not error:
            try:
                query("INSERT INTO users (nama,nim,email,password) VALUES (%s,%s,%s,%s)",
                      (nama, nim, email, hash_password(pw)))
                flash("Registrasi berhasil. Silakan login.", "success")
                return redirect(url_for("login"))
            except mysql.connector.IntegrityError:
                error = "Email atau NIM sudah terdaftar."
        flash(error, "danger")
    return render_template("auth/register.html")


@app.post("/logout")
def logout():
    session.clear()
    flash("Anda sudah logout.", "success")
    return redirect(url_for("login"))


# ---------- Dashboard & pengaduan ----------
SQL_PENGADUAN = """SELECT p.*, k.nama_kategori, u.nama, u.nim FROM pengaduan p
    JOIN kategori k ON k.id=p.kategori_id JOIN users u ON u.id=p.user_id"""


def daftar_pengaduan(status="", cari="", batas=None):
    syarat, args = [], []
    if g.user["role"] == "mahasiswa":  # hanya milik sendiri
        syarat.append("p.user_id=%s")
        args.append(g.user["id"])
    if status in STATUS:
        syarat.append("p.status=%s")
        args.append(status)
    if cari:
        syarat.append("(p.judul LIKE %s OR u.nama LIKE %s)")
        args += [f"%{cari}%"] * 2
    sql = SQL_PENGADUAN
    if syarat:
        sql += " WHERE " + " AND ".join(syarat)
    sql += " ORDER BY p.created_at DESC, p.id DESC"
    if batas:
        sql += " LIMIT %s"
        args.append(batas)
    return query(sql, args)


def ambil_pengaduan(id):
    p = query(SQL_PENGADUAN + " WHERE p.id=%s", (id,), one=True)
    # pengaduan orang lain dianggap tidak ada bagi mahasiswa
    if not p or (g.user["role"] != "admin" and p["user_id"] != g.user["id"]):
        abort(404)
    return p


@app.route("/dashboard")
@wajib_login()
def dashboard():
    sql, args = "SELECT status, COUNT(*) AS jumlah FROM pengaduan", ()
    if g.user["role"] == "mahasiswa":
        sql, args = sql + " WHERE user_id=%s", (g.user["id"],)
    hitung = {r["status"]: r["jumlah"] for r in query(sql + " GROUP BY status", args)}
    statistik = {"Total": sum(hitung.values()), **{s: hitung.get(s, 0) for s in STATUS}}
    return render_template(f"{g.user['role']}/dashboard.html", statistik=statistik,
                           data=daftar_pengaduan(batas=5))


@app.route("/pengaduan")
@wajib_login()
def pengaduan():
    folder = "admin/data.html" if g.user["role"] == "admin" else "mahasiswa/riwayat.html"
    data = daftar_pengaduan(request.args.get("status", ""), request.args.get("cari", "").strip())
    return render_template(folder, data=data, STATUS=STATUS)


@app.route("/pengaduan/baru", methods=["GET", "POST"])
@wajib_login("mahasiswa")
def buat():
    kategori = query("SELECT * FROM kategori ORDER BY nama_kategori")
    if request.method == "POST":
        judul, deskripsi, kat = isian("judul"), isian("deskripsi"), isian("kategori_id")
        error = None
        if kat not in [str(k["id"]) for k in kategori]:
            error = "Pilih kategori yang tersedia."
        elif not 5 <= len(judul) <= 150:
            error = "Judul harus 5-150 karakter."
        elif not 10 <= len(deskripsi) <= 2000:
            error = "Deskripsi harus 10-2000 karakter."
        foto = None
        if not error:
            foto, error = simpan_foto(request.files.get("foto"))
        if not error:
            query("""INSERT INTO pengaduan (user_id,kategori_id,judul,deskripsi,foto)
                     VALUES (%s,%s,%s,%s,%s)""", (g.user["id"], kat, judul, deskripsi, foto))
            flash("Pengaduan berhasil dikirim.", "success")
            return redirect(url_for("pengaduan"))
        flash(error, "danger")
    return render_template("mahasiswa/buat.html", kategori=kategori)


@app.route("/pengaduan/<int:id>", methods=["GET", "POST"])
@wajib_login()
def detail(id):
    p = ambil_pengaduan(id)
    if request.method == "POST":
        if g.user["role"] != "admin":
            abort(403)
        status, tanggapan = isian("status"), isian("tanggapan")
        if status not in STATUS or len(tanggapan) > 2000:
            flash("Status tidak valid atau tanggapan lebih dari 2000 karakter.", "danger")
        else:
            query("UPDATE pengaduan SET status=%s, tanggapan_admin=%s WHERE id=%s",
                  (status, tanggapan or None, id))
            flash("Pengaduan berhasil diperbarui.", "success")
        return redirect(url_for("detail", id=id))
    return render_template(f"{g.user['role']}/detail.html", p=p, STATUS=STATUS)


@app.post("/pengaduan/<int:id>/hapus")
@wajib_login("admin")
def hapus_pengaduan(id):
    p = ambil_pengaduan(id)
    query("DELETE FROM pengaduan WHERE id=%s", (id,))
    hapus_foto(p["foto"])
    flash("Pengaduan dihapus.", "success")
    return redirect(url_for("pengaduan"))


@app.route("/foto/<int:id>")
@wajib_login()
def foto(id):
    p = ambil_pengaduan(id)
    if not p["foto"]:
        abort(404)
    return send_from_directory(Config.UPLOAD_FOLDER, p["foto"])


# ---------- Profil ----------
@app.route("/profil", methods=["GET", "POST"])
@wajib_login("mahasiswa")
def profil():
    if request.method == "POST":
        nama, lama, baru = isian("nama"), request.form.get("lama", ""), request.form.get("baru", "")
        if not 3 <= len(nama) <= 100:
            flash("Nama harus 3-100 karakter.", "danger")
        elif baru and not check_password_hash(g.user["password"], lama):
            flash("Password lama salah.", "danger")
        elif baru and len(baru) < 8:
            flash("Password baru minimal 8 karakter.", "danger")
        else:
            pw = hash_password(baru) if baru else g.user["password"]
            query("UPDATE users SET nama=%s, password=%s WHERE id=%s", (nama, pw, g.user["id"]))
            flash("Profil diperbarui.", "success")
            return redirect(url_for("profil"))
    return render_template("mahasiswa/profil.html")


# ---------- Admin: kategori ----------
@app.route("/kategori", methods=["GET", "POST"])
@wajib_login("admin")
def kategori():
    if request.method == "POST":
        id, nama, desk = isian("id"), isian("nama"), isian("deskripsi")
        if not 3 <= len(nama) <= 100 or len(desk) > 255:
            flash("Nama 3-100 karakter, deskripsi maksimal 255.", "danger")
        else:
            try:
                if id:
                    query("UPDATE kategori SET nama_kategori=%s, deskripsi=%s WHERE id=%s",
                          (nama, desk, id))
                else:
                    query("INSERT INTO kategori (nama_kategori,deskripsi) VALUES (%s,%s)",
                          (nama, desk))
                flash("Kategori disimpan.", "success")
            except mysql.connector.IntegrityError:
                flash("Nama kategori sudah ada.", "danger")
        return redirect(url_for("kategori"))
    return render_template("admin/kategori.html",
                           data=query("SELECT * FROM kategori ORDER BY nama_kategori"))


@app.post("/kategori/<int:id>/hapus")
@wajib_login("admin")
def hapus_kategori(id):
    try:
        query("DELETE FROM kategori WHERE id=%s", (id,))
        flash("Kategori dihapus.", "success")
    except mysql.connector.IntegrityError:
        flash("Kategori masih dipakai pengaduan, tidak bisa dihapus.", "danger")
    return redirect(url_for("kategori"))


# ---------- Admin: mahasiswa ----------
def ambil_mahasiswa(id):
    m = query("SELECT * FROM users WHERE id=%s AND role='mahasiswa'", (id,), one=True)
    return m or abort(404)


@app.route("/mahasiswa")
@wajib_login("admin")
def mahasiswa():
    data = query("SELECT * FROM users WHERE role='mahasiswa' ORDER BY nama")
    return render_template("admin/mahasiswa.html", data=data)


@app.route("/mahasiswa/<int:id>", methods=["GET", "POST"])
@wajib_login("admin")
def edit_mahasiswa(id):
    m = ambil_mahasiswa(id)
    if request.method == "POST":
        nama, nim, email = isian("nama"), isian("nim"), isian("email").lower()
        baru = request.form.get("baru", "")
        error = cek_identitas(nama, nim, email)
        if not error and baru and len(baru) < 8:
            error = "Password baru minimal 8 karakter."
        if not error:
            try:
                pw = hash_password(baru) if baru else m["password"]
                query("UPDATE users SET nama=%s,nim=%s,email=%s,password=%s WHERE id=%s",
                      (nama, nim, email, pw, id))
                flash("Data mahasiswa diperbarui.", "success")
                return redirect(url_for("mahasiswa"))
            except mysql.connector.IntegrityError:
                error = "Email atau NIM sudah dipakai."
        flash(error, "danger")
    return render_template("admin/edit_mahasiswa.html", m=m)


@app.post("/mahasiswa/<int:id>/hapus")
@wajib_login("admin")
def hapus_mahasiswa(id):
    ambil_mahasiswa(id)
    daftar_foto = query("SELECT foto FROM pengaduan WHERE user_id=%s", (id,))
    query("DELETE FROM users WHERE id=%s", (id,))
    for p in daftar_foto:
        hapus_foto(p["foto"])
    flash("Mahasiswa beserta pengaduannya dihapus.", "success")
    return redirect(url_for("mahasiswa"))


@app.errorhandler(413)
def terlalu_besar(e):
    flash("Ukuran foto maksimal 2 MB.", "danger")
    return redirect(url_for("buat"))


if __name__ == "__main__":
    app.run(debug=os.getenv("FLASK_DEBUG") == "1")
