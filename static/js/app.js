// Konfirmasi sebelum menghapus
document.querySelectorAll("form[data-konfirmasi]").forEach(form => {
  form.addEventListener("submit", e => {
    if (!confirm(form.dataset.konfirmasi)) e.preventDefault();
  });
});

// Cek ukuran dan tampilkan pratinjau foto
const foto = document.getElementById("foto");
if (foto) {
  foto.addEventListener("change", () => {
    const file = foto.files[0];
    const gambar = document.getElementById("pratinjau");
    gambar.classList.add("d-none");
    if (!file) return;
    if (file.size > 1.9 * 1024 * 1024) {
      alert("Ukuran foto terlalu besar. Pilih foto di bawah 1,9 MB.");
      foto.value = "";
      return;
    }
    gambar.src = URL.createObjectURL(file);
    gambar.classList.remove("d-none");
  });
}
