[app]

# Nama aplikasi yang kelihatan di skrin telefon
title = M3U Tool

# Nama modul / folder utama (huruf kecil, tanpa jarak atau simbol khas)
package.name = m3utool

# Domain unik pakej Android
package.domain = org.example

# Sumber kod dan fail yang perlu dimasukkan ke dalam APK
source.dir = .
source.include_exts = py,png,jpg,kv,atlas,m3u

# Versi aplikasi
version = 0.1

# Kebergantungan Python (pastikan tiada ruang kosong selepas koma)
requirements = python3,kivy

# Orientasi skrin (portrait sesuai untuk telefon)
orientation = portrait

# Penuh skrin (0 = bar status atas kekal kelihatan)
fullscreen = 0

# Keizinan Android asas (internet untuk semakan URL/kemas kini kelak)
android.permissions = INTERNET

# Target API, minimum API, build-tools & NDK Android
android.api = 33
android.minapi = 21
android.build_tools_version = 33.0.2
android.ndk = 25b

# Terima lesen Android SDK/NDK secara automatik dalam CI
android.accept_sdk_license = True

[buildozer]

# Tahap log (1 atau 2 membantu melihat butiran jika berlaku ralat)
log_level = 2

# Semak jika dijalankan sebagai root (berguna pada pelayan CI Linux)
warn_on_root = 1
