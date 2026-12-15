from kivy.app import App
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.label import Label
from kivy.uix.scrollview import ScrollView
from kivy.uix.textinput import TextInput

from m3u_tool import evaluate_playlist, parse_m3u, remove_duplicates, to_m3u

DEFAULT_SAMPLE = """#EXTM3U
#EXTINF:-1 group-title="Berita",Berita 24
https://example.com/berita24.m3u8
#EXTINF:-1 group-title="Berita",Berita 24
https://example.com/berita24.m3u8
#EXTINF:-1,Saluran Tiada Kumpulan
bukan-url-sah
"""


class M3UManagerLayout(BoxLayout):
    def __init__(self, **kwargs):
        super().__init__(orientation="vertical", padding=12, spacing=10, **kwargs)

        self.title_label = Label(
            text="M3U Playlist Tool",
            size_hint_y=None,
            height="40dp",
            bold=True,
        )
        self.add_widget(self.title_label)

        self.input_box = TextInput(
            text=DEFAULT_SAMPLE,
            size_hint_y=0.38,
            multiline=True,
        )
        self.add_widget(self.input_box)

        self.process_btn = Button(
            text="Buang Pendua & Nilai Kualiti",
            size_hint_y=None,
            height="48dp",
        )
        self.process_btn.bind(on_press=self.process_m3u)
        self.add_widget(self.process_btn)

        self.result_label = Label(
            text="Tekan butang di atas untuk melihat laporan dan hasil M3U.",
            size_hint_y=None,
            halign="left",
            valign="top",
            text_size=(self.width, None),
        )
        self.result_label.bind(
            width=lambda instance, value: setattr(instance, "text_size", (value - 16, None)),
            texture_size=lambda instance, value: setattr(instance, "height", value[1] + 20),
        )

        scroll = ScrollView(size_hint_y=0.45)
        scroll.add_widget(self.result_label)
        self.add_widget(scroll)

    def process_m3u(self, _instance):
        raw_text = self.input_box.text
        entries = parse_m3u(raw_text)
        cleaned_entries, removed_count = remove_duplicates(entries)
        report = evaluate_playlist(cleaned_entries)
        cleaned_m3u = to_m3u(cleaned_entries)

        summary = (
            f"Entri asal: {len(entries)} | Pendua dibuang: {removed_count}\n"
            f"URL sah: {report['valid_urls']}/{report['total_entries']} | "
            f"Tiada kumpulan: {report['missing_group']}\n"
            f"Skor Kualiti: {report['quality_score']}/100\n\n"
            f"--- Hasil M3U Bersih ---\n{cleaned_m3u}"
        )
        self.result_label.text = summary


class M3UApp(App):
    def build(self):
        return M3UManagerLayout()


if __name__ == "__main__":
    M3UApp().run()
