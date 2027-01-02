import subprocess
import threading
import array
import math
from PyQt6.QtWidgets import QWidget
from PyQt6.QtCore import QTimer
from PyQt6.QtGui import QPainter, QColor, QLinearGradient


class SpectrumWidget(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedHeight(38)
        self.num_bars = 44
        self.bars = [2.0] * self.num_bars
        self.peaks = [2.0] * self.num_bars
        self.peak_hold = [0] * self.num_bars
        self.targets = [2.0] * self.num_bars
        self.active = False
        self.dancer = None
        self.accent = QColor("#ff8800")

        self._lock = threading.Lock()
        self._running = True
        self._thread = threading.Thread(target=self._audio_loop, daemon=True)
        self._thread.start()

        self.t = QTimer(self)
        self.t.timeout.connect(self._step)
        self.t.start(16)

    def set_active(self, state):
        self.active = bool(state)

    def _get_default_monitor(self):
        try:
            sink = subprocess.check_output(
                ["pactl", "get-default-sink"], text=True, stderr=subprocess.DEVNULL
            ).strip()
            if sink:
                return f"{sink}.monitor"
        except Exception:
            pass

        try:
            out = subprocess.check_output(
                ["pactl", "list", "short", "sources"], text=True, stderr=subprocess.DEVNULL
            )
            fallback = None
            for line in out.splitlines():
                parts = line.split()
                if len(parts) >= 2 and ".monitor" in parts[1]:
                    if "RUNNING" in line:
                        return parts[1]
                    if fallback is None:
                        fallback = parts[1]
            if fallback:
                return fallback
        except Exception:
            pass
        return "@DEFAULT_MONITOR@"

    def _audio_loop(self):
        rate = 48000
        n_samples = 1024
        bytes_per_read = n_samples * 2

        freqs = [55.0 * ((14000.0 / 55.0) ** (i / (self.num_bars - 1))) for i in range(self.num_bars)]
        coeffs = [2.0 * math.cos((2.0 * math.pi * f) / rate) for f in freqs]

        window = [0.5 * (1.0 - math.cos((2.0 * math.pi * i) / (n_samples - 1))) for i in range(n_samples)]
        agc_max = 0.25

        while self._running:
            monitor = self._get_default_monitor()
            proc = None
            try:
                proc = subprocess.Popen(
                    [
                        "parec",
                        "--format=s16le",
                        f"--rate={rate}",
                        "--channels=1",
                        "--latency-msec=20",
                        "--device", monitor
                    ],
                    stdout=subprocess.PIPE,
                    stderr=subprocess.DEVNULL
                )
                while self._running and proc.poll() is None:
                    raw = proc.stdout.read(bytes_per_read)
                    if not raw or len(raw) < bytes_per_read:
                        break

                    if not self.active:
                        with self._lock:
                            self.targets = [2.0] * self.num_bars
                        continue

                    arr = array.array("h")
                    arr.frombytes(raw)
                    samples = [s / 32768.0 for s in arr]

                    rms = math.sqrt(sum(s * s for s in samples) / n_samples)
                    if rms < 0.0003:
                        with self._lock:
                            self.targets = [2.0] * self.num_bars
                        continue

                    win_samples = [samples[i] * window[i] for i in range(n_samples)]
                    raw_mags = []
                    for i, coeff in enumerate(coeffs):
                        q1 = 0.0
                        q2 = 0.0
                        for x in win_samples:
                            q0 = coeff * q1 - q2 + x
                            q2 = q1
                            q1 = q0
                        mag = math.sqrt(max(0.0, q1 * q1 + q2 * q2 - q1 * q2 * coeff))
                        curve = 1.15 if i < 8 else (1.0 + (i / self.num_bars) * 2.2)
                        raw_mags.append(mag * curve)

                    frame_peak = max(raw_mags) if raw_mags else 0.25
                    if frame_peak > agc_max:
                        agc_max = frame_peak
                    else:
                        agc_max = max(0.08, agc_max * 0.985 + frame_peak * 0.015)

                    max_h = float(self.height() - 4)
                    new_targets = []
                    for m in raw_mags:
                        norm = min(1.0, m / (agc_max * 0.85))
                        h = 2.0 + (norm ** 0.65) * (max_h - 2.0)
                        new_targets.append(h)

                    with self._lock:
                        self.targets = new_targets
            except Exception:
                with self._lock:
                    self.targets = [2.0] * self.num_bars
            finally:
                if proc and proc.poll() is None:
                    proc.terminate()
            if self._running:
                threading.Event().wait(0.5)

    def _step(self):
        with self._lock:
            current_targets = list(self.targets)

        for i in range(self.num_bars):
            target = current_targets[i] if self.active else 2.0
            if target > self.bars[i]:
                self.bars[i] = self.bars[i] * 0.22 + target * 0.78
            else:
                self.bars[i] = self.bars[i] * 0.68 + target * 0.32

            if self.bars[i] >= self.peaks[i]:
                self.peaks[i] = self.bars[i]
                self.peak_hold[i] = 12
            else:
                if self.peak_hold[i] > 0:
                    self.peak_hold[i] -= 1
                else:
                    self.peaks[i] = max(2.0, self.peaks[i] - 0.9)
        if self.dancer is not None and self.active:
            mh = max(1.0, float(self.height() - 4))
            b = sum(self.bars[:5]) / (5.0 * mh)
            m = sum(self.bars[8:22]) / (14.0 * mh)
            h = sum(self.bars[26:]) / (18.0 * mh)
            self.dancer.feed_audio(b, m, h)
        self.update()

    def paintEvent(self, e):
        p = QPainter(self)
        step = self.width() / self.num_bars
        w = max(2, int(step) - 2)
        h_total = self.height()

        grad = QLinearGradient(0, h_total, 0, 0)
        grad.setColorAt(0.0, self.accent.darker(120))
        grad.setColorAt(0.65, self.accent)
        grad.setColorAt(1.0, self.accent.lighter(165))
        peak_color = self.accent.lighter(180)

        for i, h in enumerate(self.bars):
            bh = int(h)
            x = int(i * step) + 1
            p.fillRect(x, h_total - bh, w, bh, grad)
            if self.peaks[i] > 3.5:
                py = int(h_total - self.peaks[i] - 2)
                p.fillRect(x, max(0, py), w, 2, peak_color)

    def closeEvent(self, e):
        self._running = False
        super().closeEvent(e)
