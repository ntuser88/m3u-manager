from urllib.parse import urlparse


def parse_m3u(content: str) -> list[dict]:
    """Membaca kandungan teks M3U dan menukar kepada senarai entri."""
    entries = []
    current_info = None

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

            current_info = {
                "title": title,
                "group": group,
                "url": "",
            }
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


def is_valid_url(url: str) -> bool:
    """Menyemak format asas URL (http atau https serta ada domain)."""
    parsed = urlparse(url)
    return parsed.scheme in ("http", "https") and bool(parsed.netloc)


def evaluate_playlist(entries: list[dict]) -> dict:
    """Menilai kesihatan asas playlist dan mengira skor (0 hingga 100)."""
    total = len(entries)
    if total == 0:
        return {
            "total_entries": 0,
            "valid_urls": 0,
            "missing_group": 0,
            "quality_score": 0,
        }

    valid_urls = sum(1 for item in entries if is_valid_url(item["url"]))
    missing_group = sum(1 for item in entries if item["group"] == "Tiada Kumpulan")

    url_ratio = valid_urls / total
    group_ratio = (total - missing_group) / total
    score = round(((url_ratio * 0.7) + (group_ratio * 0.3)) * 100)

    return {
        "total_entries": total,
        "valid_urls": valid_urls,
        "missing_group": missing_group,
        "quality_score": score,
    }


def to_m3u(entries: list[dict]) -> str:
    """Menukar semula senarai entri kepada format teks #EXTM3U."""
    lines = ["#EXTM3U"]
    for item in entries:
        lines.append(
            f'#EXTINF:-1 group-title="{item["group"]}",{item["title"]}'
        )
        lines.append(item["url"])
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    sample_text = """#EXTM3U
#EXTINF:-1 group-title="Berita",Berita 24
https://example.com/berita24.m3u8
#EXTINF:-1 group-title="Berita",Berita 24
https://example.com/berita24.m3u8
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
