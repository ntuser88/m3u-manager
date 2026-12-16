import os
from pathlib import Path

from kivy.app import App
from kivy.clock import mainthread
from kivy.core.clipboard import Clipboard
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.label import Label
from kivy.uix.scrollview import ScrollView
from kivy.uix.spinner import Spinner
from kivy.uix.textinput import TextInput
from kivy.utils import platform

from m3u_tool import (
    clear_entry_drm,
    evaluate_playlist,
    parse_m3u,
    remove_duplicates,
    set_entry_drm,
    to_m3u,
)

DEFAULT_SAMPLE = """#EXTM3U
#EXTINF:-1 group-title="Berita",Berita 24
https://example.com/berita24.m3u8
#EXTINF:-1 group-title="Berita",Berita 24
https://example.com/berita24.m3u8
#EXTINF:-1 group-title="Sukan",Saluran DRM Widevine
#KODIPROP:inputstream.adaptive.license_type=widevine
#KODIPROP:inputstream.adaptive.license_key=https://license.example.com/wv
https://example.com/sukan.mpd
#EXTINF:-1,Saluran Tiada Kumpulan
bukan-url-sah
"""

PICK_M3U_REQUEST = 1001
CREATE_M3U_REQUEST = 1002
DRM_TYPE_OPTIONS = ["tiada", "widevine", "playready", "clearkey"]


class M3UManagerLayout(BoxLayout):
    def __init__(self, **kwargs):
        super().__init__(orientation="vertical", padding=10, spacing=6, **kwargs)
        self.last_cleaned_m3u = ""
        self.last_entries = []
        self._syncing_drm_ui = False
        self._android_bound = False

        self.title_label = Label(
            text="M3U Playlist Tool",
            size_hint_y=None,
            height="34dp",
            bold=True,
        )
        self.add_widget(self.title_label)

        # Baris butang tindakan atas: Pilih Fail & Simpan M3U
        top_actions = BoxLayout(size_hint_y=None, height="40dp", spacing=8)

        self.pick_btn = Button(text="Pilih Fail M3U")
        self.pick_btn.bind(on_press=self.pick_m3u_file)
        top_actions.add_widget(self.pick_btn)

        self.save_btn = Button(text="Simpan M3U")
        self.save_btn.bind(on_press=self.save_cleaned_m3u)
        top_actions.add_widget(self.save_btn)

        self.add_widget(top_actions)

        self.input_box = TextInput(
            text=DEFAULT_SAMPLE,
            size_hint_y=0.26,
            multiline=True,
        )
        self.add_widget(self.input_box)

        # Baris butang pemprosesan & salin hasil
        mid_actions = BoxLayout(size_hint_y=None, height="42dp", spacing=8)

        self.process_btn = Button(text="Buang Pendua & Nilai Kualiti")
        self.process_btn.bind(on_press=self.process_m3u)
        mid_actions.add_widget(self.process_btn)

        self.copy_btn = Button(text="Salin Hasil", size_hint_x=0.35)
        self.copy_btn.bind(on_press=self.copy_cleaned_m3u)
        mid_actions.add_widget(self.copy_btn)

        self.add_widget(mid_actions)

        # Panel tambah / sunting DRM untuk saluran terpilih
        drm_box = BoxLayout(orientation="vertical", size_hint_y=None, height="114dp", spacing=5)

        drm_row_1 = BoxLayout(size_hint_y=None, height="34dp", spacing=6)
        self.channel_spinner = Spinner(
            text="Tiada saluran",
            values=[],
            size_hint_x=0.62,
        )
        self.channel_spinner.bind(text=self._on_channel_selected)
        drm_row_1.add_widget(self.channel_spinner)

        self.drm_type_spinner = Spinner(
            text="tiada",
            values=DRM_TYPE_OPTIONS,
            size_hint_x=0.38,
        )
        drm_row_1.add_widget(self.drm_type_spinner)
        drm_box.add_widget(drm_row_1)

        drm_row_2 = BoxLayout(size_hint_y=None, height="34dp", spacing=6)
        self.license_input = TextInput(
            hint_text="License key / URL lesen / ClearKey",
            multiline=False,
            size_hint_x=0.62,
        )
        drm_row_2.add_widget(self.license_input)

        self.apply_drm_btn = Button(
            text="Kemas Kini DRM",
            size_hint_x=0.38,
        )
        self.apply_drm_btn.bind(on_press=self.apply_drm_to_selected_channel)
        drm_row_2.add_widget(self.apply_drm_btn)
        drm_box.add_widget(drm_row_2)

        self.status_label = Label(
            text="Status: Sedia",
            size_hint_y=None,
            height="26dp",
            halign="left",
            valign="middle",
        )
        self.status_label.bind(
            size=lambda instance, value: setattr(instance, "text_size", (value[0], value[1]))
        )
        drm_box.add_widget(self.status_label)

        self.add_widget(drm_box)

        self.result_label = Label(
            text="Tekan butang di atas untuk melihat laporan dan hasil M3U.",
            size_hint_y=None,
            halign="left",
            valign="top",
        )
        self.result_label.bind(
            width=lambda instance, value: setattr(instance, "text_size", (max(value - 16, 10), None)),
            texture_size=lambda instance, value: setattr(instance, "height", value[1] + 24),
        )

        scroll = ScrollView(size_hint_y=0.40)
        scroll.add_widget(self.result_label)
        self.add_widget(scroll)

        if platform == "android":
            self._init_android_hooks()

    def _init_android_hooks(self):
        if self._android_bound:
            return
        try:
            from android import activity
            from android.permissions import Permission, request_permissions

            activity.bind(on_activity_result=self._on_activity_result)
            self._android_bound = True

            request_permissions(
                [Permission.READ_EXTERNAL_STORAGE, Permission.WRITE_EXTERNAL_STORAGE]
            )
        except Exception as exc:
            self.set_status(f"Amaran Android init: {exc}")

    @mainthread
    def set_status(self, message):
        self.status_label.text = f"Status: {message}"

    @mainthread
    def _apply_loaded_text(self, content, label_info="Fail M3U dimuatkan"):
        self.input_box.text = content
        self.set_status(label_info)

    def _refresh_channel_spinner(self, entries):
        self._syncing_drm_ui = True
        try:
            if not entries:
                self.channel_spinner.values = []
                self.channel_spinner.text = "Tiada saluran"
                self.drm_type_spinner.text = "tiada"
                self.license_input.text = ""
                return

            labels = [f"{idx + 1}. {item.get('title', 'Tanpa Tajuk')}" for idx, item in enumerate(entries)]
            self.channel_spinner.values = labels
            self.channel_spinner.text = labels[0]
            self._load_entry_drm_to_fields(entries[0])
        finally:
            self._syncing_drm_ui = False

    def _get_selected_entry_index(self) -> int | None:
        text = self.channel_spinner.text or ""
        if "." not in text:
            return None
        prefix = text.split(".", 1)[0].strip()
        if not prefix.isdigit():
            return None
        idx = int(prefix) - 1
        if 0 <= idx < len(self.last_entries):
            return idx
        return None

    def _load_entry_drm_to_fields(self, entry: dict):
        drm = entry.get("drm") or {}
        drm_type = (drm.get("type") or "").strip().lower()
        license_key = (drm.get("license_key") or "").strip()

        if drm_type in DRM_TYPE_OPTIONS:
            self.drm_type_spinner.text = drm_type
        elif drm_type:
            if drm_type not in self.drm_type_spinner.values:
                self.drm_type_spinner.values = list(self.drm_type_spinner.values) + [drm_type]
            self.drm_type_spinner.text = drm_type
        else:
            self.drm_type_spinner.text = "tiada"

        self.license_input.text = license_key

    def _on_channel_selected(self, _spinner, _value):
        if self._syncing_drm_ui:
            return
        idx = self._get_selected_entry_index()
        if idx is None:
            return
        self._syncing_drm_ui = True
        try:
            self._load_entry_drm_to_fields(self.last_entries[idx])
        finally:
            self._syncing_drm_ui = False

    def apply_drm_to_selected_channel(self, _instance):
        if not self.last_entries:
            self.process_m3u(None)

        idx = self._get_selected_entry_index()
        if idx is None:
            self.set_status("Pilih saluran dahulu sebelum kemas kini DRM.")
            return

        entry = self.last_entries[idx]
        selected_type = (self.drm_type_spinner.text or "tiada").strip().lower()
        license_key = (self.license_input.text or "").strip()

        if selected_type == "tiada":
            clear_entry_drm(entry)
            status_msg = f"DRM dibuang untuk: {entry.get('title', 'Saluran')}"
        else:
            set_entry_drm(entry, drm_type=selected_type, license_key=license_key)
            status_msg = f"DRM ({selected_type}) dikemas kini untuk: {entry.get('title', 'Saluran')}"

        self._render_entries_result(
            entries=self.last_entries,
            original_count=len(self.last_entries),
            removed_count=0,
            status_msg=status_msg,
        )

    def pick_m3u_file(self, _instance):
        if platform == "android":
            try:
                from jnius import autoclass

                PythonActivity = autoclass("org.kivy.android.PythonActivity")
                Intent = autoclass("android.content.Intent")

                intent = Intent(Intent.ACTION_OPEN_DOCUMENT)
                intent.addCategory(Intent.CATEGORY_OPENABLE)
                intent.setType("*/*")
                PythonActivity.mActivity.startActivityForResult(intent, PICK_M3U_REQUEST)
                self.set_status("Membuka pemilih fail...")
            except Exception as exc:
                self.set_status(f"Gagal buka pemilih fail: {exc}")
        else:
            for candidate in ("playlist.m3u", "playlist.m3u8", "sample.m3u"):
                if os.path.exists(candidate):
                    with open(candidate, "r", encoding="utf-8", errors="replace") as f:
                        self._apply_loaded_text(f.read(), f"Dimuatkan dari {candidate}")
                    return
            self.set_status("Mod desktop: letakkan playlist.m3u di folder projek untuk diuji.")

    def _read_uri_text(self, uri):
        from jnius import autoclass

        PythonActivity = autoclass("org.kivy.android.PythonActivity")
        ByteArrayOutputStream = autoclass("java.io.ByteArrayOutputStream")

        resolver = PythonActivity.mActivity.getContentResolver()
        input_stream = resolver.openInputStream(uri)
        if input_stream is None:
            raise RuntimeError("InputStream kosong/tidak dapat dibuka.")

        buffer_stream = ByteArrayOutputStream()
        try:
            while True:
                b = input_stream.read()
                if b == -1:
                    break
                buffer_stream.write(b)
            buffer_stream.flush()
            raw_bytes = bytes(buffer_stream.toByteArray())
            return raw_bytes.decode("utf-8", errors="replace")
        finally:
            try:
                buffer_stream.close()
            finally:
                input_stream.close()

    def _write_uri_text(self, uri, text_content):
        from jnius import autoclass

        PythonActivity = autoclass("org.kivy.android.PythonActivity")
        String = autoclass("java.lang.String")

        resolver = PythonActivity.mActivity.getContentResolver()
        output_stream = resolver.openOutputStream(uri, "wt")
        if output_stream is None:
            raise RuntimeError("OutputStream kosong/tidak dapat dibuka.")

        try:
            java_bytes = String(text_content).getBytes("UTF-8")
            output_stream.write(java_bytes)
            output_stream.flush()
        finally:
            output_stream.close()

    def _on_activity_result(self, request_code, result_code, data):
        if request_code not in (PICK_M3U_REQUEST, CREATE_M3U_REQUEST):
            return

        try:
            from jnius import autoclass

            Activity = autoclass("android.app.Activity")

            if result_code != Activity.RESULT_OK or data is None:
                self.set_status("Tindakan dibatalkan.")
                return

            uri = data.getData()
            if uri is None:
                self.set_status("URI fail tidak sah.")
                return

            if request_code == PICK_M3U_REQUEST:
                content = self._read_uri_text(uri)
                self._apply_loaded_text(content, "Fail M3U berjaya dimuatkan.")

            elif request_code == CREATE_M3U_REQUEST:
                text_to_save = self.last_cleaned_m3u or self.input_box.text
                self._write_uri_text(uri, text_to_save)
                self.set_status("Fail M3U berjaya disimpan.")

        except Exception as exc:
            self.set_status(f"Ralat pemprosesan fail: {exc}")

    def _format_drm_summary(self, report: dict) -> str:
        drm_total = report.get("drm_entries", 0)
        drm_valid = report.get("valid_drm_entries", 0)
        drm_invalid = report.get("invalid_drm_entries", 0)
        drm_types = report.get("drm_types") or {}

        if drm_types:
            types_str = ", ".join(f"{k}:{v}" for k, v in drm_types.items())
        else:
            types_str = "tiada"

        return (
            f"DRM: {drm_total} saluran (Sah: {drm_valid}, Tidak lengkap/rosak: {drm_invalid}) "
            f"| Jenis: {types_str}"
        )

    def _render_entries_result(
        self,
        entries: list[dict],
        original_count: int,
        removed_count: int,
        status_msg: str = "Selesai diproses.",
    ):
        report = evaluate_playlist(entries)
        cleaned_m3u = to_m3u(entries)

        self.last_entries = entries
        self.last_cleaned_m3u = cleaned_m3u

        drm_line = self._format_drm_summary(report)
        summary = (
            f"Entri asal: {original_count} | Pendua dibuang: {removed_count}\n"
            f"URL sah: {report['valid_urls']}/{report['total_entries']} | "
            f"Tiada kumpulan: {report['missing_group']}\n"
            f"{drm_line}\n"
            f"Skor Kualiti: {report['quality_score']}/100\n\n"
            f"--- Hasil M3U Bersih ---\n{cleaned_m3u}"
        )
        self.result_label.text = summary
        self.set_status(status_msg)

    def process_m3u(self, _instance):
        raw_text = self.input_box.text
        entries = parse_m3u(raw_text)
        cleaned_entries, removed_count = remove_duplicates(entries)

        self._refresh_channel_spinner(cleaned_entries)
        self._render_entries_result(
            entries=cleaned_entries,
            original_count=len(entries),
            removed_count=removed_count,
            status_msg="Selesai diproses.",
        )

    def copy_cleaned_m3u(self, _instance):
        text_to_copy = self.last_cleaned_m3u or self.input_box.text.strip()
        if not text_to_copy:
            self.set_status("Tiada teks untuk disalin.")
            return
        Clipboard.copy(text_to_copy)
        self.set_status("Hasil M3U bersih disalin ke clipboard.")

    def save_cleaned_m3u(self, _instance):
        text_to_save = self.last_cleaned_m3u
        if not text_to_save:
            self.process_m3u(None)
            text_to_save = self.last_cleaned_m3u

        if not text_to_save:
            self.set_status("Tiada hasil M3U untuk disimpan.")
            return

        if platform == "android":
            try:
                from jnius import autoclass

                PythonActivity = autoclass("org.kivy.android.PythonActivity")
                Intent = autoclass("android.content.Intent")

                intent = Intent(Intent.ACTION_CREATE_DOCUMENT)
                intent.addCategory(Intent.CATEGORY_OPENABLE)
                intent.setType("*/*")
                intent.putExtra(Intent.EXTRA_TITLE, "cleaned_playlist.m3u")
                PythonActivity.mActivity.startActivityForResult(intent, CREATE_M3U_REQUEST)
                self.set_status("Memilih lokasi simpan fail...")
                return
            except Exception as exc:
                self.set_status(f"SAF simpan gagal, cuba simpan terus: {exc}")

        try:
            if platform == "android":
                from android.storage import primary_external_storage_path

                target_dir = Path(primary_external_storage_path()) / "Download"
            else:
                target_dir = Path.cwd() / "output"

            target_dir.mkdir(parents=True, exist_ok=True)
            out_path = target_dir / "cleaned_playlist.m3u"
            out_path.write_text(text_to_save, encoding="utf-8")
            self.set_status(f"Disimpan ke: {out_path}")
        except Exception as exc:
            self.set_status(f"Gagal simpan fail: {exc}")


class M3UApp(App):
    def build(self):
        return M3UManagerLayout()


if __name__ == "__main__":
    M3UApp().run()
