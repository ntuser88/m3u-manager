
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

# Python-for-Android
p4a.bootstrap = sdl2
p4a.branch = master

# Orientasi skrin
orientation = portrait

# Paparan skrin
fullscreen = 0

# Keizinan Android
android.permissions = INTERNET

# Android SDK
android.api = 33
android.minapi = 21

# Android NDK
android.ndk = 25b

# Seni bina CPU
android.archs = arm64-v8a

# Terima lesen SDK secara automatik
android.accept_sdk_license = True

[buildozer]

# Tahap log
log_level = 2

# Amaran root
warn_on_root = 1
