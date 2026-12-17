"""Small Tk desktop application. All engine and download work runs off the UI thread."""

import sys
import tkinter as tk
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from queue import SimpleQueue
from tkinter import filedialog, messagebox, ttk

from app.desktop.player import Player
from app.desktop.runtime import WINE_SIZE, WINE_SOURCE, install_wine, needs_wine
from app.speech.synthesis import synthesize
from app.voices.catalog import PACKS, VOICES, ReplayError, Voice, required
from app.voices.packages import fetch, present

BG = "#151a22"
SIDE = "#10141b"
PANEL = "#202733"
EDGE = "#313c4b"
INK = "#f3f6fa"
MUTED = "#a3b2c5"
MINT = "#65e5c4"
FONT = {"win32": "Segoe UI", "darwin": "Helvetica"}.get(sys.platform, "DejaVu Sans")


def row(parent, **pack):
    box = tk.Frame(parent, bg=parent["bg"])
    box.pack(fill="x", **pack)
    return box


def label(parent, text="", color=INK, size=10, bold=False):
    return tk.Label(parent, text=text, fg=color, bg=parent["bg"], font=(FONT, size, "bold" if bold else "normal"), bd=0)


def button(parent, text, action, *, primary=False, link=False):
    bg, fg = (MINT, SIDE) if primary else (PANEL, INK)
    if link:
        bg, fg = parent["bg"], MINT
    return tk.Button(
        parent,
        text=text,
        command=action,
        bg=bg,
        fg=fg,
        bd=0,
        relief="flat",
        cursor="hand2",
        activebackground="#8af5d9" if primary else EDGE,
        activeforeground=fg,
        disabledforeground="#76859a",
        font=(FONT, 10, "normal" if link else "bold"),
        padx=0 if link else 17,
        pady=1 if link else 10,
        highlightthickness=0,
    )


def entry(parent, variable, width):
    return tk.Entry(
        parent,
        textvariable=variable,
        bg=PANEL,
        fg=INK,
        relief="flat",
        bd=0,
        width=width,
        font=(FONT, 11),
        insertbackground=INK,
        selectbackground="#276356",
        selectforeground=INK,
    )


def icon(root):
    img = tk.PhotoImage(width=32, height=32, master=root)
    img.put(SIDE, to=(0, 0, 32, 32))
    for pos, h in enumerate((4, 9, 14, 7, 11, 5)):
        x = 3 + pos * 5
        img.put(MINT, to=(x, 16 - h, x + 3, 16 + h))
    return img


def available(voice: Voice) -> bool:
    return all(present(p) for p in required(voice.id))


class App:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.executor = ThreadPoolExecutor(max_workers=1)
        self.busy = False
        self.audio = None
        self.voice = VOICES["boris"]
        self.search, self.speed, self.pitch = (tk.StringVar() for _ in range(3))
        self.icon = icon(root)
        root.iconphoto(True, self.icon)
        root.title("SAPI4 Replay")
        root.configure(bg=BG)
        root.geometry("920x600")
        root.minsize(830, 555)
        self._sidebar()
        self._editor()
        self._refresh()
        self._select(self.voice)
        root.protocol("WM_DELETE_WINDOW", self.close)
        root.bind("<Control-Return>", lambda _: self.render())
        root.bind("<Control-s>", lambda _: self.render(save=True))
        root.bind("<Escape>", lambda _: self.player.stop())
        self.text.bind("<<Modified>>", self._edit)
        for option in (self.pitch, self.speed):
            option.trace_add("write", self.invalidate)
        if sys.platform == "win32":
            root.bind("<Control-KeyPress>", self._shortcut, add=True)
        elif sys.platform == "darwin":
            root.bind("<Command-Return>", lambda _: self.render())
            root.bind("<Command-s>", lambda _: self.render(save=True))

    def _shortcut(self, event):
        # Windows with a Cyrillic keyboard layout reports non-Latin keysyms to Tk.
        if not isinstance(event.widget, (tk.Text, tk.Entry, tk.Spinbox)):
            return
        key = {65: "SelectAll", 67: "Copy", 86: "Paste", 88: "Cut", 90: "Undo"}.get(event.keycode)
        if key and event.keysym.lower() != chr(event.keycode).lower():
            event.widget.event_generate(f"<<{key}>>")

    def _sidebar(self):
        side = tk.Frame(self.root, bg=SIDE, width=284)
        side.pack(side="left", fill="y")
        side.pack_propagate(False)
        header = row(side, padx=20, pady=(23, 24))
        tk.Label(header, image=self.icon, bg=SIDE).pack(side="left")
        label(header, "SAPI4 Replay", size=15, bold=True).pack(side="left", padx=8)
        line = row(side, padx=22, pady=(0, 10))
        label(line, "ГОЛОСА", MUTED, 9, True).pack(side="left")
        self.count = label(line, color=MUTED, size=9)
        self.count.pack(side="right")
        search_box = row(side, padx=18, pady=(0, 12))
        search_box.config(bg=PANEL)
        label(search_box, "Поиск", MUTED).pack(side="left", padx=(9, 4))
        search = entry(search_box, self.search, 10)
        search.pack(side="left", fill="x", expand=True, ipady=7)
        button(search_box, " × ", lambda: self.search.set(""), link=True).pack(side="right", padx=3)
        self.search.trace_add("write", self._filter)
        self.root.bind("<Control-f>", lambda _: search.focus_set())
        footer = tk.Frame(side, bg=SIDE)
        footer.pack(side="bottom", fill="x", padx=18, pady=12)
        self.local = label(footer, color=MUTED, size=9)
        self.local.pack(side="left")
        self.get_all = button(footer, "Загрузить все", lambda: self._download(all_packs=True), link=True)
        self.get_all.pack(side="right")
        style = ttk.Style()
        style.theme_use("clam")
        style.configure(
            "Treeview",
            background=SIDE,
            foreground=INK,
            rowheight=34,
            font=(FONT, 10),
            borderwidth=0,
            fieldbackground=SIDE,
            relief="flat",
        )
        style.layout("Treeview", [("Treeview.treearea", {"sticky": "nswe"})])
        style.map("Treeview", background=[("selected", "#17443f")], foreground=[("selected", MINT)])
        style.configure(
            "Vertical.TScrollbar",
            troughcolor=SIDE,
            background=EDGE,
            borderwidth=0,
            arrowsize=11,
            lightcolor=EDGE,
            darkcolor=EDGE,
            bordercolor=SIDE,
            arrowcolor=MUTED,
        )
        tree = ttk.Treeview(side, show="", columns=("name", "lang"), selectmode="browse")
        tree.column("name", width=158, minwidth=110)
        tree.column("lang", width=62, minwidth=58, stretch=False, anchor="e")
        scroll = ttk.Scrollbar(side, command=tree.yview)
        scroll.pack(side="right", fill="y", padx=(0, 5))
        tree.configure(yscrollcommand=scroll.set)
        tree.pack(fill="both", expand=True, padx=(16, 8))
        tree.tag_configure("missing", foreground=MUTED)
        tree.bind("<<TreeviewSelect>>", self._changed_voice)
        self.tree = tree

    def _editor(self):
        main = tk.Frame(self.root, bg=BG)
        main.pack(fill="both", expand=True, padx=32, pady=(23, 26))
        line = row(main)
        self.engine = label(line, color=MINT, size=10, bold=True)
        self.engine.pack(side="left")
        self.state = label(line, color=MUTED, size=10)
        self.state.pack(side="right")
        heading = row(main, pady=(0, 17))
        self.name = label(heading, size=24, bold=True)
        self.name.pack(side="left")
        self.lang = label(heading, color=MUTED, size=11)
        self.lang.pack(side="left", padx=14, pady=(11, 0))
        title = row(main, pady=(0, 8))
        self.chars = label(title, color=MUTED, size=10, bold=True)
        self.chars.pack(side="left")
        button(title, "Вставить пример", self.example, link=True).pack(side="right")
        self.text = tk.Text(
            main,
            height=4,
            width=30,
            bg=PANEL,
            fg=INK,
            font=(FONT, 14),
            bd=0,
            padx=16,
            pady=12,
            insertbackground=MINT,
            relief="flat",
            wrap="word",
            undo=True,
            spacing3=4,
            selectbackground="#276356",
            selectforeground=INK,
            highlightthickness=1,
            highlightbackground=EDGE,
            highlightcolor=MINT,
        )
        self.text.pack(fill="both", expand=True)
        params = row(main, pady=(18, 19))
        self.fields = []
        for title, var in (("Скорость", self.speed), ("Высота", self.pitch)):
            label(params, title, MUTED).pack(side="left", padx=(0, 8))
            field = tk.Spinbox(
                params,
                textvariable=var,
                width=6,
                font=(FONT, 11),
                justify="center",
                bg=PANEL,
                fg=INK,
                insertbackground=INK,
                relief="flat",
                bd=0,
                buttonbackground=MUTED,
                highlightthickness=0,
            )
            field.pack(side="left", ipady=7, padx=(0, 16))
            self.fields.append(field)
        button(params, "Сброс", self.reset, link=True).pack(side="right")
        self.presets = tk.Frame(params, bg=BG)
        for speed in (128, 144):
            button(self.presets, f"{speed} / 77", lambda s=speed: self.profile(s), link=True).pack(side="left", padx=7)
        tk.Frame(main, bg=EDGE, height=1).pack(fill="x")
        line = row(main, pady=(15, 5))
        label(line, "АУДИО", MUTED, 9, True).pack(side="left")
        self.status = label(line, color=MUTED, size=10)
        self.status.pack(side="right")
        self.player = Player(main, self.play_finished)
        self.player.pack(fill="x")
        actions = row(main, pady=(14, 0))
        self.play = button(actions, "", self.render, primary=True)
        self.play.pack(side="left")
        self.save = button(actions, "Сохранить WAV", lambda: self.render(save=True))
        self.save.pack(side="right")
        label(actions, "Ctrl + Enter", MUTED, 9).pack(side="left", padx=12)

    def _refresh(self):
        installed = {key for key, pack in PACKS.items() if present(pack)}
        self.ready = {key for key in installed if all(p.id in installed for p in required(key))}
        total = sum(v.pack.id in self.ready for v in VOICES.values())
        self.local.config(text=f"На диске   {total} / {len(VOICES)}")
        self._controls()
        self._filter()

    def _filter(self, *_):
        query = self.search.get().strip().casefold()
        self.tree.delete(*self.tree.get_children())
        priority = ("boris", "svetlana", "sam", "mike", "mary", "brutus", "freddy", "peter-us")
        ordered = sorted(VOICES.values(), key=lambda v: priority.index(v.id) if v.id in priority else len(priority))
        for v in ordered:
            meta = f"{v.name} {v.id} {v.pack.language} {v.pack.locale} {v.pack.engine} {v.pack.id}"
            meta += {"boris": " Борис", "svetlana": " Светлана"}.get(v.id, "")
            if query in meta.casefold():
                self.tree.insert(
                    "",
                    "end",
                    iid=v.id,
                    values=("  " + v.name + (" · V6.03" if v.pack.id == "lhttsenu" else ""), v.pack.locale + "  "),
                    tags=() if v.pack.id in self.ready else ("missing",),
                )
        self.count.config(text=f"{len(self.tree.get_children())} / {len(VOICES)}")
        if self.tree.exists(self.voice.id):
            self.tree.selection_set(self.voice.id)
            self.tree.see(self.voice.id)

    def _changed_voice(self, _):
        selection = self.tree.selection()
        if selection and selection[0] != self.voice.id:
            self._select(VOICES[selection[0]])

    def _select(self, voice):
        replace = self.words() in ("", self.voice.pack.example)
        self.voice = voice
        self.engine.config(text=voice.pack.engine)
        self.name.config(text=voice.name)
        self.lang.config(text=voice.pack.language)
        if replace:
            self.example()
        for field, limits in zip(self.fields, (voice.speed, voice.pitch), strict=True):
            field.config(from_=limits.low, to=limits.high, state="disabled" if limits.low == limits.high else "normal")
        if voice.id == "boris":
            self.presets.pack(side="right", padx=9)
            self.profile(128)
        else:
            self.presets.pack_forget()
            self.reset()
        self.invalidate()
        self._controls()

    def words(self):
        return self.text.get("1.0", "end-1c")

    def example(self):
        self.text.delete("1.0", "end")
        self.text.insert("1.0", self.voice.pack.example)
        self._edit()

    def reset(self):
        self.speed.set(str(self.voice.speed.default))
        self.pitch.set(str(self.voice.pitch.default))

    def profile(self, speed):
        self.speed.set(str(speed))
        self.pitch.set("77")

    def _edit(self, *_):
        if self.text.edit_modified():
            self.text.edit_modified(False)
            self.chars.config(text=f"ТЕКСТ    ·    {len(self.words())} зн.")
            self.invalidate()

    def invalidate(self, *_):
        self.audio = None
        self.player.clear()
        if not self.busy:
            self.status.config(text="")

    def _controls(self):
        ready = available(self.voice)
        self.get_all.config(state="disabled" if self.busy or len(self.ready) == len(PACKS) else "normal")
        self.state.config(text="●  На диске" if ready else "○  Пакет не загружен")
        self.play.config(
            text="▶   Прослушать" if ready else "Загрузить пакет", state="disabled" if self.busy else "normal"
        )
        self.save.config(state="normal" if ready and not self.busy else "disabled")

    def play_finished(self):
        self._controls()

    def _job(self, title, work, done, *, progress=None):
        self.busy = True
        self.status.config(text=title)
        self._controls()
        future = self.executor.submit(work)

        def poll():
            if progress is not None:
                while not progress.empty():
                    self.status.config(text=progress.get())
            if not future.done():
                self.root.after(50, poll)
                return
            self.busy = False
            self._controls()
            self.status.config(text="")
            try:
                done(future.result())
            except Exception as exc:
                messagebox.showerror("SAPI4 Replay", str(exc), parent=self.root)

        poll()

    def _download(self, *, all_packs=False):
        target = "all" if all_packs else self.voice.id
        missing = [p for p in required(target) if not present(p)]
        if not missing:
            self._refresh()
            return
        files = "все недостающие пакеты" if all_packs else ", ".join(p.urls[0].rsplit("/", 1)[-1] for p in missing)
        size = sum(p.size for p in missing) / 1_000_000
        msg = (
            f"Загрузить {files} ({size:.1f} МБ)?\n\n"
            "Программа проверит SHA-256 и извлечёт компоненты без запуска установщиков. "
            "На них действуют условия правообладателей."
        )
        if messagebox.askokcancel("Загрузка компонентов", msg, parent=self.root):
            progress = SimpleQueue()
            order = {p.id: i for i, p in enumerate(missing, start=1)}

            def report(key):
                if key in order:
                    progress.put(f"Пакет {order[key]} / {len(missing)}   ·   {key}")

            def install():
                try:
                    fetch(target, progress=report)
                except (ReplayError, OSError) as exc:
                    return exc
                return None

            def finish(error):
                self._refresh()
                if error:
                    raise error

            self._job("Загрузка и проверка…", install, finish, progress=progress)

    def render(self, save=False):
        if self.busy:
            return
        if self.player.job is not None:
            self.player.stop()
            if not save:
                return
        if not available(self.voice):
            self._download()
            return
        if needs_wine():
            if not messagebox.askokcancel(
                "Wine 11.0",
                f"Для синтеза нужен Wine. Скачать сборку {WINE_SOURCE} с GitHub ({WINE_SIZE / 1e6:.1f} МБ) "
                "и распаковать её в папку приложения? Системные пакеты останутся без изменений.",
                parent=self.root,
            ):
                return
            self._job("Загрузка и проверка Wine…", install_wine, lambda _: self.render(save))
            return
        output = None
        if save:
            output = filedialog.asksaveasfilename(
                parent=self.root,
                initialfile=self.voice.id + ".wav",
                defaultextension=".wav",
                filetypes=[("Аудио WAV", "*.wav")],
            )
            if not output:
                return
        if self.audio is not None:
            try:
                self._output(output)
            except (OSError, RuntimeError) as exc:
                messagebox.showerror("SAPI4 Replay", str(exc), parent=self.root)
            return
        voice, text = self.voice.id, self.words()
        params = (self.speed.get(), self.pitch.get())

        def work():
            try:
                speed, pitch = (int(x) if x.strip() else None for x in params)
            except ValueError as exc:
                raise ReplayError("Для скорости и высоты введи числа или оставь поля пустыми.") from exc
            return synthesize(text, voice=voice, speed=speed, pitch=pitch)

        def done(data):
            if output:
                Path(output).write_bytes(data)
            if (voice, text, *params) == (self.voice.id, self.words(), self.speed.get(), self.pitch.get()):
                self.status.config(text=self.player.set_audio(data))
                self.audio = data
                if not output:
                    self._output(None)

        self._job("Синтез речи…", work, done)

    def _output(self, path):
        if path:
            Path(path).write_bytes(self.audio)
        else:
            self.player.play()
            self.play.config(text="■   Остановить")

    def close(self):
        self.player.close()
        self.executor.shutdown(wait=False, cancel_futures=True)
        self.root.destroy()


def main():
    root = tk.Tk()
    App(root)
    root.mainloop()
