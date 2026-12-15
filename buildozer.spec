
[app]

# Nama aplikasi
title = M3U Tool

# Nama pakej
package.name = m3utool
package.domain = org.example

# Sumber aplikasi
source.dir = .
source.include_exts = py,png,jpg,kv,atlas,m3u

# Versi aplikasi
version = 0.1

# Kebergantungan Python
requirements = python3,kivy

# Versi Python untuk Android
p4a.bootstrap = sdl2
p4a.branch = develop
p4a.python_version = 3.11

# Orientasi skrin
orientation = portrait

# Paparan skrin
fullscreen = 0

# Keizinan Android
android.permissions = INTERNET

# Konfigurasi Android
android.api = 33
android.minapi = 21
android.build_tools_version = 33.0.2
android.ndk = 25b

# Lesen Android SDK
android.accept_sdk_license = True

[buildozer]

# Tahap log
log_level = 2

# Amaran root
warn_on_root = 1
