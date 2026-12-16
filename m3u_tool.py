import json
import re
from urllib.parse import urlparse


def _normalize_drm_type(raw_type: str) -> str:
    """Menormalkan nama jenis DRM (contoh: com.widevine.alpha -> widevine)."""
    cleaned = (raw_type or "").strip().lower()
    if not cleaned:
        return ""
    if "widevine" in cleaned:
        return "widevine"
    if "playready" in cleaned:
        return "playready"
    if "clearkey" in cleaned:
        return "clearkey"
    if "fairplay" in cleaned:
        return "fairplay"
    return cleaned


def _parse_attr_list(text: str) -> dict[str, str]:
    """Mengurai pasangan atribut KEY=VALUE atau KEY=\"VALUE\"."""
    attrs: dict[str, str] = {}
    for match in re.finditer(r'([A-Za-z0-9_.-]+)=("([^"]*)"|([^,\s]+))', text):
        key = match.group(1).strip()
        val = match.group(3) if match.group(3) is not None else (match.group(4) or "")
        attrs[key] = val.strip()
    return attrs


def is_valid_license_key(license_key: str, drm_type: str = "") -> bool:
    """Menyemak sama ada license_key / URL lesen kelihatan sah secara asas."""
    value = (license_key or "").strip()
    if not value:
        return False

    # Jika URL penuh (pelayan lesen atau clearkey URL)
    if is_valid_url(value):
        return True

    # Jika JSON ClearKey (contoh: {"keys":[{"k":"...","kid":"..."}]})
    if value.startswith("{"):
        try:
            parsed = json.loads(value)
            if isinstance(parsed, dict) and ("keys" in parsed or len(parsed) > 0):
                return True
        except Exception:
            return False

    # Jika format hex kid:key atau pasangan key:value bukan kosong
    norm_type = _normalize_drm_type(drm_type)
    if ":" in value:
        left, right = [part.strip() for part in value.split(":", 1)]
        if left and right:
            if norm_type == "clearkey":
                hex_part = left + right
                return bool(re.fullmatch(r"[0-9a-fA-F]+", hex_part)) and len(hex_part) % 2 == 0
            return True

    # Token/kunci teks biasa sekurang-kurangnya 8 aksara tanpa ruang kosong
    if norm_type == "clearkey":
        return bool(re.fullmatch(r"[0-9a-fA-F+/=_-]{8,}", value))

    return len(value) >= 8 and not any(ch.isspace() for ch in value)


def validate_entry_drm(entry: dict) -> tuple[bool, str]:
    """
    Menilai status DRM sesuatu entri.
    Mengembalikan (is_ok, status_label):
      - (True, "none")    : Tiada DRM
      - (True, "valid")   : Ada DRM dan konfigurasi asas lengkap
      - (False, "invalid"): Ada tanda DRM tetapi jenis atau kunci/URL lesen tidak lengkap/sah
    """
    drm = entry.get("drm") or {}
    drm_type = _normalize_drm_type(drm.get("type", ""))
    license_key = (drm.get("license_key") or "").strip()
    has_ext_key = bool(drm.get("ext_x_key"))
    has_any_drm = bool(drm_type or license_key or has_ext_key or drm.get("kodiprop"))

    if not has_any_drm:
        return True, "none"

    if has_ext_key and not drm_type and not license_key:
        return True, "valid"

    if not drm_type:
        return False, "invalid"

    if not is_valid_license_key(license_key, drm_type):
        return False, "invalid"

    return True, "valid"


def set_entry_drm(
    entry: dict,
    drm_type: str,
    license_key: str = "",
    manifest_type: str = "",
    extra_kodiprop: dict[str, str] | None = None,
) -> dict:
    """Menetapkan atau mengemas kini maklumat DRM pada entri saluran."""
    norm_type = _normalize_drm_type(drm_type)
    kodiprop = dict((entry.get("drm") or {}).get("kodiprop") or {})

    if norm_type:
        kodiprop["inputstream.adaptive.license_type"] = norm_type
    else:
        kodiprop.pop("inputstream.adaptive.license_type", None)

    clean_key = (license_key or "").strip()
    if clean_key:
        kodiprop["inputstream.adaptive.license_key"] = clean_key
    else:
        kodiprop.pop("inputstream.adaptive.license_key", None)

    clean_manifest = (manifest_type or "").strip()
    if clean_manifest:
        kodiprop["inputstream.adaptive.manifest_type"] = clean_manifest

    if extra_kodiprop:
        for k, v in extra_kodiprop.items():
            if k.strip():
                kodiprop[k.strip()] = str(v).strip()

    existing_ext_key = (entry.get("drm") or {}).get("ext_x_key", "")
    entry["drm"] = {
        "enabled": bool(norm_type or clean_key or existing_ext_key or kodiprop),
        "type": norm_type,
        "license_key": clean_key,
        "manifest_type": clean_manifest or kodiprop.get("inputstream.adaptive.manifest_type", ""),
        "kodiprop": kodiprop,
        "ext_x_key": existing_ext_key,
    }
    return entry


def clear_entry_drm(entry: dict) -> dict:
    """Membuang semua maklumat DRM daripada entri saluran."""
    entry["drm"] = {
        "enabled": False,
        "type": "",
        "license_key": "",
        "manifest_type": "",
        "kodiprop": {},
        "ext_x_key": "",
    }
    return entry


def _new_entry(title: str, group: str) -> dict:
    return {
        "title": title,
        "group": group,
        "url": "",
        "drm": {
            "enabled": False,
            "type": "",
            "license_key": "",
            "manifest_type": "",
            "kodiprop": {},
            "ext_x_key": "",
        },
    }


def parse_m3u(content: str) -> list[dict]:
    """Membaca kandungan teks M3U (termasuk tag DRM #KODIPROP / #EXT-X-KEY) kepada senarai entri."""
    entries: list[dict] = []
    current_info: dict | None = None

    for raw_line in content.splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#EXTM3U"):
            continue

        if line.startswith("#EXTINF:"):
            parts = line.split(",", 1)
            meta_part = parts[0]
            title = parts[1].strip() if len(parts) > 1 else "Tanpa Tajuk"

            group = "Tiada Kumpulan"
            marker = 'group-title="'
            if marker in meta_part:
                start = meta_part.find(marker) + len(marker)
                end = meta_part.find('"', start)
                if end != -1:
                    group = meta_part[start:end].strip() or "Tiada Kumpulan"

            current_info = _new_entry(title=title, group=group)

        elif line.startswith("#KODIPROP:") and current_info is not None:
            prop_body = line[len("#KODIPROP:"):].strip()
            if "=" in prop_body:
                prop_key, prop_val = prop_body.split("=", 1)
                prop_key = prop_key.strip()
                prop_val = prop_val.strip()
                drm = current_info["drm"]
                drm["kodiprop"][prop_key] = prop_val
                drm["enabled"] = True

                if prop_key == "inputstream.adaptive.license_type":
                    drm["type"] = _normalize_drm_type(prop_val)
                elif prop_key == "inputstream.adaptive.license_key":
                    drm["license_key"] = prop_val
                elif prop_key == "inputstream.adaptive.manifest_type":
                    drm["manifest_type"] = prop_val

        elif line.startswith("#EXT-X-KEY:") and current_info is not None:
            drm = current_info["drm"]
            drm["ext_x_key"] = line
            attrs = _parse_attr_list(line[len("#EXT-X-KEY:"):])
            method = attrs.get("METHOD", "").upper()
            if method and method != "NONE":
                drm["enabled"] = True
                if not drm["type"]:
                    drm["type"] = _normalize_drm_type(method)
                if not drm["license_key"] and attrs.get("URI"):
                    drm["license_key"] = attrs["URI"]

        elif not line.startswith("#") and current_info is not None:
            current_info["url"] = line
            entries.append(current_info)
            current_info = None

    return entries


def remove_duplicates(entries: list[dict]) -> tuple[list[dict], int]:
    """Membuang entri dengan URL pendua dan mengembalikan jumlah yang dibuang."""
    seen_urls = set()
    cleaned = []
    removed_count = 0

    for item in entries:
        url = item["url"]
        if url in seen_urls:
            removed_count += 1
        else:
            seen_urls.add(url)
            cleaned.append(item)

    return cleaned, removed_count


def filter_by_group(entries: list[dict], group_name: str) -> list[dict]:
    """Menapis entri mengikut nama kumpulan (group-title)."""
    target = group_name.strip().lower()
    return [item for item in entries if item["group"].lower() == target]


def filter_by_drm(entries: list[dict], mode: str = "all") -> list[dict]:
    """
    Menapis entri mengikut status DRM:
      - "all"    : Semua entri
      - "drm"    : Hanya entri yang mempunyai DRM
      - "no_drm" : Hanya entri tanpa DRM
      - "invalid": Hanya entri DRM yang konfigurasinya tidak sah/tidak lengkap
      - jenis DRM spesifik (contoh: "widevine", "playready", "clearkey")
    """
    m = (mode or "all").strip().lower()
    if m == "all":
        return list(entries)
    if m == "drm":
        return [item for item in entries if validate_entry_drm(item)[1] != "none"]
    if m == "no_drm":
        return [item for item in entries if validate_entry_drm(item)[1] == "none"]
    if m == "invalid":
        return [item for item in entries if validate_entry_drm(item)[1] == "invalid"]

    return [
        item
        for item in entries
        if _normalize_drm_type((item.get("drm") or {}).get("type", "")) == m
    ]


def is_valid_url(url: str) -> bool:
    """Menyemak format asas URL (http atau https serta ada domain)."""
    parsed = urlparse(url)
    return parsed.scheme in ("http", "https") and bool(parsed.netloc)


def evaluate_playlist(entries: list[dict]) -> dict:
    """Menilai kesihatan playlist (termasuk DRM) dan mengira skor (0 hingga 100)."""
    total = len(entries)
    if total == 0:
        return {
            "total_entries": 0,
            "valid_urls": 0,
            "missing_group": 0,
            "drm_entries": 0,
            "valid_drm_entries": 0,
            "invalid_drm_entries": 0,
            "drm_types": {},
            "quality_score": 0,
        }

    valid_urls = sum(1 for item in entries if is_valid_url(item["url"]))
    missing_group = sum(1 for item in entries if item["group"] == "Tiada Kumpulan")

    drm_entries = 0
    valid_drm_entries = 0
    invalid_drm_entries = 0
    drm_types: dict[str, int] = {}

    for item in entries:
        _, status = validate_entry_drm(item)
        if status == "none":
            continue
        drm_entries += 1
        dtype = _normalize_drm_type((item.get("drm") or {}).get("type", "")) or "tidak_dinyatakan"
        drm_types[dtype] = drm_types.get(dtype, 0) + 1
        if status == "valid":
            valid_drm_entries += 1
        else:
            invalid_drm_entries += 1

    url_ratio = valid_urls / total
    group_ratio = (total - missing_group) / total
    drm_ratio = (valid_drm_entries / drm_entries) if drm_entries > 0 else 1.0

    # 60% URL sah, 25% kumpulan lengkap, 15% konfigurasi DRM sah
    score = round(((url_ratio * 0.60) + (group_ratio * 0.25) + (drm_ratio * 0.15)) * 100)

    return {
        "total_entries": total,
        "valid_urls": valid_urls,
        "missing_group": missing_group,
        "drm_entries": drm_entries,
        "valid_drm_entries": valid_drm_entries,
        "invalid_drm_entries": invalid_drm_entries,
        "drm_types": drm_types,
        "quality_score": score,
    }


def to_m3u(entries: list[dict]) -> str:
    """Menukar semula senarai entri (termasuk tag DRM) kepada format teks #EXTM3U."""
    lines = ["#EXTM3U"]
    for item in entries:
        lines.append(
            f'#EXTINF:-1 group-title="{item["group"]}",{item["title"]}'
        )

        drm = item.get("drm") or {}
        kodiprop = dict(drm.get("kodiprop") or {})

        drm_type = _normalize_drm_type(drm.get("type", ""))
        license_key = (drm.get("license_key") or "").strip()
        manifest_type = (drm.get("manifest_type") or "").strip()

        if drm_type and "inputstream.adaptive.license_type" not in kodiprop:
            kodiprop["inputstream.adaptive.license_type"] = drm_type
        if license_key and "inputstream.adaptive.license_key" not in kodiprop:
            kodiprop["inputstream.adaptive.license_key"] = license_key
        if manifest_type and "inputstream.adaptive.manifest_type" not in kodiprop:
            kodiprop["inputstream.adaptive.manifest_type"] = manifest_type

        for prop_key, prop_val in kodiprop.items():
            if prop_val:
                lines.append(f"#KODIPROP:{prop_key}={prop_val}")

        ext_x_key = (drm.get("ext_x_key") or "").strip()
        if ext_x_key:
            lines.append(ext_x_key)

        lines.append(item["url"])
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    sample_text = """#EXTM3U
#EXTINF:-1 group-title="Berita",Berita 24
https://example.com/berita24.m3u8
#EXTINF:-1 group-title="Berita",Berita 24
https://example.com/berita24.m3u8
#EXTINF:-1 group-title="Sukan",Saluran DRM Widevine
#KODIPROP:inputstream.adaptive.license_type=widevine
#KODIPROP:inputstream.adaptive.license_key=https://license.example.com/wv
https://example.com/sukan.mpd
#EXTINF:-1,Saluran Tanpa Kumpulan
bukan-url-sah
"""

    parsed = parse_m3u(sample_text)
    deduped, removed = remove_duplicates(parsed)
    report = evaluate_playlist(deduped)

    print("Jumlah asal:", len(parsed))
    print("Pendua dibuang:", removed)
    print("Laporan penilaian:", report)
    print("\n--- Hasil Eksport M3U ---")
    print(to_m3u(deduped))
