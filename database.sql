CREATE DATABASE IF NOT EXISTS helpdesk_kampus CHARACTER SET utf8mb4;
USE helpdesk_kampus;

CREATE TABLE IF NOT EXISTS users (
  id INT AUTO_INCREMENT PRIMARY KEY,
  nama VARCHAR(100) NOT NULL,
  nim VARCHAR(20) UNIQUE,
  email VARCHAR(120) NOT NULL UNIQUE,
  password VARCHAR(255) NOT NULL,
  role ENUM('admin','mahasiswa') NOT NULL DEFAULT 'mahasiswa',
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS kategori (
  id INT AUTO_INCREMENT PRIMARY KEY,
  nama_kategori VARCHAR(100) NOT NULL UNIQUE,
  deskripsi VARCHAR(255)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS pengaduan (
  id INT AUTO_INCREMENT PRIMARY KEY,
  user_id INT NOT NULL,
  kategori_id INT NOT NULL,
  judul VARCHAR(150) NOT NULL,
  deskripsi TEXT NOT NULL,
  foto VARCHAR(100),
  status ENUM('Menunggu','Diproses','Selesai','Ditolak') NOT NULL DEFAULT 'Menunggu',
  tanggapan_admin TEXT,
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
  FOREIGN KEY (kategori_id) REFERENCES kategori(id) ON DELETE RESTRICT
) ENGINE=InnoDB;

INSERT IGNORE INTO kategori (nama_kategori, deskripsi) VALUES
('Ruang Kelas','Kursi, meja, papan tulis, proyektor'),
('Listrik & AC','Lampu, stopkontak, pendingin ruangan'),
('Toilet & Air','Kebersihan toilet dan saluran air'),
('Internet','Wi-Fi dan jaringan kampus'),
('Lainnya','Fasilitas lain');

-- Akun admin awal: admin@kampus.ac.id / Admin123!
INSERT IGNORE INTO users (nama, email, password, role) VALUES
('Administrator','admin@kampus.ac.id','pbkdf2:sha256:600000$202fbe9ebfa1c0bf$1bc8c6b76531ea971c94f7b194c000271d7f91e7de03623828600d2456296cc0','admin');
