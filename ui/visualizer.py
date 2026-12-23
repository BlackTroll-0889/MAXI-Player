import random
from PyQt6.QtWidgets import QWidget
from PyQt6.QtCore import QTimer
from PyQt6.QtGui import QPainter, QColor

class SpectrumWidget(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedHeight(36)
        self.bars = [2] * 40
        self.peaks = [2] * 40
        self.active = False
        self.accent = QColor("#ff8800")
        self.t = QTimer(self)
        self.t.timeout.connect(self._step)
        self.t.start(45)

    def set_active(self, state):
        self.active = state

    def _step(self):
        n = len(self.bars)
        for i in range(n):
            if self.active:
                weight = 1.15 if i < 10 else (0.95 if i < 26 else 0.8)
                target = random.randint(4, min(33, int(32 * weight)))
            else:
                target = 2
            self.bars[i] = int(self.bars[i] * 0.45 + target * 0.55)
            if self.bars[i] >= self.peaks[i]:
                self.peaks[i] = self.bars[i]
            else:
                self.peaks[i] = max(2, self.peaks[i] - 1)
        self.update()

    def paintEvent(self, e):
        p = QPainter(self)
        n = len(self.bars)
        step = self.width() / n
        w = max(2, int(step) - 2)
        hi = self.accent.lighter(145)
        for i, h in enumerate(self.bars):
            x = int(i * step) + 1
            p.fillRect(x, self.height() - h, w, h, self.accent)
            if self.active and self.peaks[i] > 3:
                p.fillRect(x, self.height() - self.peaks[i] - 2, w, 2, hi)
