"""Asynchronous local playback and a peak envelope of the last rendered WAV."""

import io
import subprocess
import sys
import tempfile
import time
import tkinter as tk
import wave
from array import array
from pathlib import Path


class Player(tk.Canvas):
    def __init__(self, parent, finished):
        super().__init__(parent, bg=parent["bg"], height=66, width=120, highlightthickness=0)
        self.temp = tempfile.TemporaryDirectory()
        self.path = Path(self.temp.name) / "preview.wav"
        self.finished = finished
        self.job = None
        self.output = None
        self.duration = 0.0
        self.peaks = []
        self.bind("<Configure>", self.draw)

    def set_audio(self, data: bytes) -> str:
        self.stop()
        self.path.write_bytes(data)
        with wave.open(io.BytesIO(data)) as wav:
            samples = array("h", wav.readframes(wav.getnframes()))
            self.duration = wav.getnframes() / wav.getframerate()
            rate = wav.getframerate()
        step = max(1, len(samples) // 1100)
        peaks = [max(map(abs, samples[i : i + step])) for i in range(0, len(samples), step)]
        high = max(peaks) or 1
        self.peaks = [(p / high) ** 0.7 for p in peaks]
        self.draw()
        return f"{self.duration:.2f} с    ·    {rate:,} Гц    ·    PCM 16 бит".replace(",", " ")

    def draw(self, event=None):
        self.delete("all")
        width, mid = self.winfo_width(), self.winfo_height() / 2
        n = max(1, width // 4)
        scale = len(self.peaks) / n
        for i in range(n):
            peak = max(self.peaks[int(i * scale) : int((i + 1) * scale) + 1], default=0)
            h = max(1, (mid - 2) * peak)
            self.create_line(4 * i + 2, mid - h, 4 * i + 2, mid + h, width=2, fill="#61ddc1" if peak else "#34434d")

    def _tick(self):
        fraction = (time.monotonic() - self.start) / self.duration
        self.delete("cursor")
        if fraction >= 1:
            self.stop()
            return
        x = fraction * self.winfo_width()
        self.create_line(x, 0, x, self.winfo_height(), fill="white", width=2, tags="cursor")
        self.job = self.after(30, self._tick)

    def play(self):
        self.stop()
        if sys.platform == "win32":
            import winsound

            winsound.PlaySound(str(self.path), winsound.SND_FILENAME | winsound.SND_ASYNC | winsound.SND_NODEFAULT)
        elif sys.platform == "darwin":
            self.output = subprocess.Popen(["/usr/bin/afplay", str(self.path)])
        else:
            import miniaudio

            try:
                stream = miniaudio.stream_file(str(self.path))
                self.output = miniaudio.PlaybackDevice()
                self.output.start(stream)
            except miniaudio.MiniaudioError as exc:
                if self.output:
                    self.output.close()
                    self.output = None
                raise RuntimeError("Не удалось открыть аудиоустройство. Можно сохранить WAV.") from exc
        self.start = time.monotonic()
        self._tick()

    def stop(self):
        if self.job is not None:
            if sys.platform == "win32":
                import winsound

                winsound.PlaySound(None, 0)
            elif sys.platform == "darwin":
                if self.output.poll() is None:
                    self.output.terminate()
                self.output.wait(timeout=2)
            else:
                self.output.close()
            self.output = None
            self.after_cancel(self.job)
            self.job = None
            self.delete("cursor")
            self.finished()

    def clear(self):
        self.stop()
        self.peaks.clear()
        self.draw()

    def close(self):
        self.stop()
        self.temp.cleanup()
