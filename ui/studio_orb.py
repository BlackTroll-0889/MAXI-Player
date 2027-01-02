from PyQt6.QtGui import QPainterPath, QConicalGradient
import os, json, math, random, time
from PyQt6.QtWidgets import (
    QWidget, QDialog, QVBoxLayout, QHBoxLayout,
    QLabel, QPushButton, QSlider, QCheckBox, QComboBox
)
from PyQt6.QtCore import Qt, QTimer, QPointF, QRectF, QEvent
from PyQt6.QtGui import QPainter, QColor, QPen, QPixmap, QPolygonF, QPainterPath, QConicalGradient

CFG_PATH = os.path.expanduser("~/.config/maxi-player-orb.json")

SCENES_10 = [
    "01. 💠 Кругові Широкі Кубики: Удар на 4 Сторони",
    "02. 🧱 Кругові Широкі 3D-Кубики + 4 Вектори",
    "03. ⚡ Кругові Широкі Кубики: Дзеркальні на 4 Сторони",
    "04. 💥 Кубики-Удар: Б'ють у Стінки на Басах/Високих",
    "05. 🔵 Кругова Шкала з Крапочок (Neon Dots)",
    "06. ⬜ Кругова Шкала з Пустих Квадратиків",
    "07. ⭕ Кругова Шкала з Пустих Кружечків",
    "08. 🔺 Кругова Шкала з Трикутничків",
    "09. ➖ Кругова Шкала з Полосок (4 Сторони)",
    "10. 🔥 Квадратні Кубики: Відліт Верхніх у Стінки + Іскри",
    "11. 🌊 Суцільне Коло як Вода (Liquid Ring)",
    "12. 💧 Рідка Вода + Бризки-Кубики в Стіни",
    "13. 🔮 Подвійна Рідка Хвиля (Океанський Пульс)"
]

class StudioOrbBackdrop(QWidget):
    SCENES = SCENES_10

    def __init__(self, list_widget):
        super().__init__(list_widget)
        self.pl = list_widget
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self.enabled = False
        self.scene_idx = 0
        self.auto_cycle = False
        self.sensitivity = 1.65
        self.brightness = 0.92
        self.bg_alpha = 165
        self._load_cfg()

        self.num_bars = 64
        self.bands32 = [0.0] * 32
        self.band_agc = [0.16] * 32
        self.smooth = [0.0] * self.num_bars
        self.peaks = [0.0] * self.num_bars
        self.sub_bass = self.punch_bass = self.warmth = self.vocal_presence = self.air_brilliance = 0.0
        self.is_playing = False
        self.last_scene_switch = time.monotonic()
        self.show_center_art = True
        self._cached_src_key = None
        self._circle_art = None

        # [x, y, vx, vy, size, hue, alpha, bounced_flag, rot_deg]
        self.fly_cubes = []
        # [x, y, vx, vy, hue, alpha]
        self.wall_sparks = []
        self.last_eject = 0.0
        self.prev_sec = [0.0] * 32

        self.pl.installEventFilter(self)
        self.resize(self.pl.size()); self.lower(); self.hide()
        self.timer = QTimer(self); self.timer.timeout.connect(self._tick); self.timer.start(16)

    def _load_cfg(self):
        try:
            if os.path.exists(CFG_PATH):
                d = json.load(open(CFG_PATH, "r", encoding="utf-8"))
                self.scene_idx = int(d.get("scene_idx", 0)) % len(SCENES_10)
                self.auto_cycle = bool(d.get("auto_cycle", False))
                self.sensitivity = float(d.get("sensitivity", 1.65))
                self.brightness = float(d.get("brightness", 0.92))
                self.bg_alpha = int(d.get("bg_alpha", 165))
                self.show_center_art = bool(d.get("show_center_art", True))
        except Exception:
            self.scene_idx = 0

    def save_cfg(self):
        try:
            os.makedirs(os.path.dirname(CFG_PATH), exist_ok=True)
            json.dump({"scene_idx": self.scene_idx, "auto_cycle": self.auto_cycle, "sensitivity": self.sensitivity, "brightness": self.brightness, "bg_alpha": self.bg_alpha, "show_center_art": self.show_center_art}, open(CFG_PATH, "w", encoding="utf-8"))
        except Exception:
            pass

    def eventFilter(self, obj, ev):
        if obj is self.pl and ev.type() == QEvent.Type.Resize:
            self.resize(self.pl.size()); self.lower()
        return False

    def set_enabled(self, state: bool):
        self.enabled = bool(state); self.setVisible(self.enabled)
        if self.enabled: self.resize(self.pl.size()); self.lower()
        self._apply_playlist_transparency()

    def _apply_playlist_transparency(self):
        vp = self.pl.viewport()
        if self.enabled:
            vp.setAutoFillBackground(False)
            self.pl.setStyleSheet(f"QListWidget {{ background-color: rgba(8, 10, 16, {self.bg_alpha}); }} QListWidget::item {{ background: transparent; }}")
        else:
            vp.setAutoFillBackground(True); self.pl.setStyleSheet("")

    def feed_bars(self, raw_bars, max_h: float, is_playing: bool):
        self.is_playing = bool(is_playing)
        if not self.enabled: return
        if not raw_bars or max_h <= 1.0 or not is_playing:
            self.bands32 = [0.0] * 32; return
        sl = len(raw_bars); raw32 = []
        for i in range(32):
            pos = (i / 31.0) * (sl - 1); i0 = int(pos); i1 = min(sl - 1, i0 + 1); fr = pos - i0
            v = max(0.0, (raw_bars[i0] * (1.0 - fr) + raw_bars[i1] * fr) / max_h)
            self.band_agc[i] = (self.band_agc[i] * 0.62 + v * 0.38) if v > self.band_agc[i] else max(0.035, self.band_agc[i] * 0.992)
            raw32.append(v / self.band_agc[i])
        floor_v = (sum(raw32) / 32.0) * 0.42
        for i in range(32):
            detail = max(0.0, raw32[i] - floor_v)
            self.bands32[i] = min(1.0, (detail * (0.85 + (i / 31.0) * 0.70) * (self.sensitivity * 0.75)) ** 0.50)
        self.sub_bass = sum(self.bands32[0:4]) / 4.0
        self.punch_bass = sum(self.bands32[4:9]) / 5.0
        self.warmth = sum(self.bands32[9:15]) / 6.0
        self.vocal_presence = sum(self.bands32[15:23]) / 8.0
        self.air_brilliance = sum(self.bands32[23:32]) / 9.0

    def set_cover_pixmap(self, pm):
        if pm is None or pm.isNull():
            self._circle_art = None
            return
        sz = 260
        scaled = pm.scaled(sz, sz, Qt.AspectRatioMode.KeepAspectRatioByExpanding, Qt.TransformationMode.SmoothTransformation)
        out = QPixmap(sz, sz)
        out.fill(Qt.GlobalColor.transparent)
        pt = QPainter(out)
        pt.setRenderHint(QPainter.RenderHint.Antialiasing)
        clip = QPainterPath()
        clip.addEllipse(0, 0, sz, sz)
        pt.setClipPath(clip)
        ox = (scaled.width() - sz) // 2
        oy = (scaled.height() - sz) // 2
        pt.drawPixmap(-ox, -oy, scaled)
        pt.end()
        self._circle_art = out
        self.update()

    def set_cover_pixmap(self, pm):
        if pm is None or pm.isNull():
            self._circle_art = None
            return
        sz = 260
        scaled = pm.scaled(sz, sz, Qt.AspectRatioMode.KeepAspectRatioByExpanding, Qt.TransformationMode.SmoothTransformation)
        out = QPixmap(sz, sz)
        out.fill(Qt.GlobalColor.transparent)
        pt = QPainter(out)
        pt.setRenderHint(QPainter.RenderHint.Antialiasing)
        clip = QPainterPath()
        clip.addEllipse(0, 0, sz, sz)
        pt.setClipPath(clip)
        ox = (scaled.width() - sz) // 2
        oy = (scaled.height() - sz) // 2
        pt.drawPixmap(-ox, -oy, scaled)
        pt.end()
        self._circle_art = out
        self.update()

    def _get_center_art(self):
        if not self.show_center_art:
            return None
        if self._circle_art is not None and not self._circle_art.isNull():
            return self._circle_art
        win = self.window()
        if win and hasattr(win, "lbl_cover"):
            cand = win.lbl_cover.pixmap()
            if cand and not cand.isNull():
                self.set_cover_pixmap(cand)
        return self._circle_art

    def _tick(self):
        if not self.enabled: return
        now = time.monotonic()
        if self.auto_cycle and (now - self.last_scene_switch) > 14.0:
            self.last_scene_switch = now; self.scene_idx = (self.scene_idx + 1) % len(self.SCENES)
        silent = (not self.is_playing) or (sum(self.bands32) / 32.0 < 0.025)
        half = self.num_bars // 2
        for i in range(self.num_bars):
            bi = int((i / self.num_bars) * 32) % 32
            mi = 31 - bi if i >= half else bi
            t = (0.045 + 0.035 * math.sin(now * 1.8 + i * 0.2)) if silent else self.bands32[mi]
            self.smooth[i] += (t - self.smooth[i]) * (0.52 if t > self.smooth[i] else 0.16)
            self.peaks[i] = self.smooth[i] if self.smooth[i] > self.peaks[i] else max(0.0, self.peaks[i] - 0.008)

        w, h = max(100, self.width()), max(100, self.height())
        for c in self.fly_cubes:
            c[0] += c[2]; c[1] += c[3]
            if not c[7]:
                hx, hy = (c[0] <= 5.0) or (c[0] >= w - 5.0), (c[1] <= 5.0) or (c[1] >= h - 5.0)
                if hx or hy:
                    c[7] = True
                    if hx: c[0] = 5.0 if c[0] <= 5.0 else w - 5.0; c[2] = -c[2] * 0.42; c[3] *= 0.65
                    if hy: c[1] = 5.0 if c[1] <= 5.0 else h - 5.0; c[3] = -c[3] * 0.42; c[2] *= 0.65
                    for _ in range(12):
                        sa = random.uniform(0, 6.283); ss = random.uniform(1.2, 4.4)
                        self.wall_sparks.append([c[0], c[1], math.cos(sa) * ss, math.sin(sa) * ss, c[5], 1.0])
            else:
                c[2] *= 0.94; c[3] *= 0.94; c[8] += 7.5; c[6] -= 0.032
        self.fly_cubes = [c for c in self.fly_cubes if c[6] > 0.02]
        for sp in self.wall_sparks: sp[0] += sp[2]; sp[1] += sp[3]; sp[2] *= 0.93; sp[3] *= 0.93; sp[5] -= 0.045
        self.wall_sparks = [sp for sp in self.wall_sparks if sp[5] > 0.02]
        self.update()

    def _draw_center_art(self, p, cx, cy, base_r, now, br):
        if not self.show_center_art:
            return
        pulse = 1.0 + self.sub_bass * 0.14 + self.punch_bass * 0.16 + self.vocal_presence * 0.05
        art_r = max(24.0, base_r * 0.78 * pulse)
        hue_ring = int((now * 50) % 360)

        # М'яке неонове кільце навколо обкладинки
        p.setPen(QPen(QColor.fromHsv(hue_ring, 225, 255, int(225 * br)), 2.4))
        p.setBrush(QColor(10, 14, 24, int(210 * br)))
        p.drawEllipse(QPointF(cx, cy), art_r + 2.0, art_r + 2.0)

        art = self._get_center_art()
        if art is not None and not art.isNull():
            p.save()
            p.setOpacity(min(1.0, 0.88 * br + 0.12))
            p.drawPixmap(QRectF(cx - art_r, cy - art_r, art_r * 2.0, art_r * 2.0), art, QRectF(0, 0, art.width(), art.height()))
            p.restore()
        else:
            # Стильний резервний значок, якщо картинка треку/радіо ще не завантажена
            p.setPen(QPen(QColor.fromHsv((hue_ring + 140) % 360, 210, 255, int(190 * br)), 1.6))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawEllipse(QPointF(cx, cy), art_r * 0.52, art_r * 0.52)
            p.drawEllipse(QPointF(cx, cy), art_r * 0.16, art_r * 0.16)

    def paintEvent(self, e):
        if not self.enabled:
            return
        try:
            p = QPainter(self)
            p.setRenderHint(QPainter.RenderHint.Antialiasing)
            w, h = self.width(), self.height()
            cx, cy = w * 0.5, h * 0.5
            now = time.monotonic()
            br = self.brightness
            sc = self.scene_idx % len(self.SCENES)
            base_r = min(w, h) * 0.21 + self.punch_bass * 12.0

            if sc >= 10:
                if sc == 11:
                    for x, y, _, _, sq, hue, al, bounced, rot_d in self.fly_cubes:
                        col = QColor.fromHsv(hue, 225, 255, int(240 * al * br))
                        p.save(); p.translate(x, y); p.rotate(rot_d)
                        p.setPen(QPen(col.lighter(160), 1.1)); p.setBrush(col)
                        p.drawRoundedRect(QRectF(-sq * 0.5, -sq * 0.5, sq, sq), 1.4, 1.4); p.restore()
                    p.setPen(Qt.PenStyle.NoPen)
                    for sx, sy, _, _, hue, al in self.wall_sparks:
                        p.setBrush(QColor.fromHsv(hue, 170, 255, int(250 * al * br)))
                        p.drawEllipse(QPointF(sx, sy), 2.3 * al + 0.6, 2.3 * al + 0.6)

                layers = ((1.0, 0.0, 230), (0.76, 1.6, 155)) if sc == 12 else ((1.0, 0.0, 235),)
                pts_n = 128
                for mult, ph_shift, al_l in layers:
                    poly = QPolygonF()
                    for k in range(pts_n):
                        ang = (k / float(pts_n)) * 6.2831853
                        idx = int((k / float(pts_n)) * self.num_bars) % self.num_bars
                        idx2 = (idx + 1) % self.num_bars
                        val = (self.smooth[idx] * 0.65 + self.smooth[idx2] * 0.35) * mult
                        ripple = math.sin(ang * 5.0 + now * 3.8 + ph_shift) * (3.5 + self.vocal_presence * 7.5)
                        rad = base_r * 0.95 + val * (min(w, h) * 0.22) + ripple
                        rx, ry = cx + math.cos(ang) * rad, cy + math.sin(ang) * rad
                        poly.append(QPointF(rx, ry))
                        if sc == 11 and mult == 1.0 and self.is_playing and val > 0.72 and len(self.fly_cubes) < 26 and random.random() < 0.06:
                            spd_out = 4.5 + val * 4.8
                            hue_s = int((math.degrees(ang) + now * 48) % 360)
                            self.fly_cubes.append([rx, ry, math.cos(ang) * spd_out, math.sin(ang) * spd_out, 5.2, hue_s, 1.0, False, math.degrees(ang)])
                    hue_w = int((190 + now * 40 + ph_shift * 50) % 360)
                    p.setBrush(QColor.fromHsv(hue_w, 220, 255, int(al_l * 0.28 * br)))
                    p.setPen(QPen(QColor.fromHsv(hue_w, 215, 255, int(al_l * br)), 2.6))
                    p.drawPolygon(poly)
                self._draw_center_art(p, cx, cy, base_r, now, br)
                return

            if sc == 9:
                for x, y, _, _, sq, hue, al, bounced, rot_d in self.fly_cubes:
                    col = QColor.fromHsv(hue, 225, 255, int(240 * al * br))
                    p.save(); p.translate(x, y); p.rotate(rot_d)
                    p.setPen(QPen(col.lighter(160), 1.1)); p.setBrush(col)
                    p.drawRoundedRect(QRectF(-sq * 0.5, -sq * 0.5, sq, sq), 1.4, 1.4); p.restore()
                p.setPen(Qt.PenStyle.NoPen)
                for sx, sy, _, _, hue, al in self.wall_sparks:
                    p.setBrush(QColor.fromHsv(hue, 170, 255, int(250 * al * br)))
                    p.drawEllipse(QPointF(sx, sy), 2.3 * al + 0.6, 2.3 * al + 0.6)

                sectors, sq, gap, max_b = 36, 5.6, 2.4, 11
                for i in range(sectors):
                    ang = math.radians(i * (360.0 / sectors)); ca, sa = math.cos(ang), math.sin(ang)
                    idx = int((i / sectors) * self.num_bars)
                    val, pk_v = self.smooth[idx], self.peaks[idx]
                    cross = abs(math.cos(2.0 * ang)) ** 3.2
                    b_val = min(1.0, val * (0.58 + 0.78 * cross) + cross * self.punch_bass * 0.25)
                    b_pk = min(1.0, pk_v * (0.58 + 0.78 * cross) + cross * self.punch_bass * 0.25)
                    hue_i = int((i * (360.0 / sectors) + now * 48) % 360)
                    blocks = max(1, int(b_val * max_b))
                    pk_b = max(blocks, int(b_pk * max_b))
                    for b in range(blocks):
                        dist = base_r * 0.92 + b * (sq + gap)
                        col_c = QColor.fromHsv(hue_i, 228, 255, int((155 + 100 * (b / float(max_b))) * br))
                        p.save(); p.translate(cx + ca * dist, cy + sa * dist); p.rotate(math.degrees(ang))
                        p.setPen(QPen(col_c.lighter(155), 1.1)); p.setBrush(col_c)
                        p.drawRoundedRect(QRectF(-sq * 0.5, -sq * 0.5, sq, sq), 1.4, 1.4); p.restore()
                    p_dist = base_r * 0.92 + pk_b * (sq + gap) + cross * 5.0 * self.air_brilliance
                    rx, ry = cx + ca * p_dist, cy + sa * p_dist
                    if self.is_playing and blocks >= max_b and len(self.fly_cubes) < 28 and random.random() < 0.25:
                        spd_out = 4.8 + b_val * 5.0
                        self.fly_cubes.append([rx, ry, ca * spd_out, sa * spd_out, sq, hue_i, 1.0, False, math.degrees(ang)])
                    p.save(); p.translate(rx, ry); p.rotate(math.degrees(ang))
                    p.setPen(Qt.PenStyle.NoPen); p.setBrush(QColor.fromHsv(hue_i, 150, 255, int(245 * br)))
                    p.drawRoundedRect(QRectF(-sq * 0.5, -sq * 0.5, sq, sq), 1.4, 1.4); p.restore()
                self._draw_center_art(p, cx, cy, base_r, now, br)
                return
            sectors, cube_h, gap = 32, 5.4, 2.4
            for i in range(sectors):
                ang = math.radians(i * (360.0 / sectors)); ca, sa = math.cos(ang), math.sin(ang)
                val, pk_v = self.smooth[i * 2], self.peaks[i * 2]
                cross = abs(math.cos(2.0 * ang)) ** 3.2
                b_val = min(1.0, val * (0.58 + 0.78 * cross) + cross * self.punch_bass * 0.25)
                b_pk = min(1.0, pk_v * (0.58 + 0.78 * cross) + cross * self.punch_bass * 0.25)
                hue_i = int((i * (360.0 / sectors) + now * 48) % 360)
                blocks = max(1, int(b_val * 12)); pk_b = max(blocks, int(b_pk * 12))
                for b in range(blocks):
                    dist = base_r * 0.92 + b * (cube_h + gap)
                    cw = max(6.5, (2.0 * math.pi * dist / sectors) * 0.78)
                    col_c = QColor.fromHsv(hue_i, 228, 255, int((155 + 100 * (b / 12.0)) * br))
                    p.save(); p.translate(cx + ca * dist, cy + sa * dist); p.rotate(math.degrees(ang) + 90.0)
                    if sc in (0, 1, 2, 3):
                        p.setPen(QPen(col_c.lighter(155), 1.1) if sc in (1, 3) else Qt.PenStyle.NoPen); p.setBrush(col_c)
                        p.drawRoundedRect(QRectF(-cw * 0.5, -cube_h * 0.5, cw, cube_h), 1.8, 1.8)
                    elif sc == 4:
                        dr = min(cw, cube_h) * 0.55; p.setPen(Qt.PenStyle.NoPen); p.setBrush(col_c); p.drawEllipse(QPointF(0, 0), dr, dr)
                    elif sc == 5:
                        sq_h = min(cw * 0.75, cube_h * 1.15); p.setPen(QPen(col_c, 1.6)); p.setBrush(Qt.BrushStyle.NoBrush); p.drawRect(QRectF(-sq_h * 0.5, -sq_h * 0.5, sq_h, sq_h))
                    elif sc == 6:
                        cr = min(cw, cube_h) * 0.52; p.setPen(QPen(col_c, 1.6)); p.setBrush(Qt.BrushStyle.NoBrush); p.drawEllipse(QPointF(0, 0), cr, cr)
                    elif sc == 7:
                        tw, th = cw * 0.45, cube_h * 0.65; p.setPen(Qt.PenStyle.NoPen); p.setBrush(col_c)
                        p.drawPolygon(QPolygonF([QPointF(0, -th), QPointF(-tw, th), QPointF(tw, th)]))
                    elif sc == 8:
                        p.setPen(QPen(col_c, 2.2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)); p.drawLine(QPointF(-cw * 0.45, 0), QPointF(cw * 0.45, 0))
                    p.restore()
                    if sc == 2 and b < 6:
                        din = base_r * 0.86 - (b + 1) * (cube_h + gap)
                        if din > 14.0:
                            cwi = max(5.0, (2.0 * math.pi * din / sectors) * 0.76)
                            p.save(); p.translate(cx + ca * din, cy + sa * din); p.rotate(math.degrees(ang) + 90.0)
                            p.setPen(Qt.PenStyle.NoPen); p.setBrush(QColor.fromHsv((hue_i + 70) % 360, 220, 255, int(185 * br)))
                            p.drawRoundedRect(QRectF(-cwi * 0.5, -cube_h * 0.45, cwi, cube_h * 0.9), 1.6, 1.6); p.restore()
                extra = (max(self.punch_bass, self.air_brilliance) - 0.55) * (min(w, h) * 0.55) * (0.4 + 0.6 * cross) if (sc == 3 and max(self.punch_bass, self.air_brilliance) > 0.55) else 0.0
                p_dist = base_r * 0.92 + pk_b * (cube_h + gap) + cross * 6.0 * self.air_brilliance + extra
                hx, hy = max(6.0, min(w - 6.0, cx + ca * p_dist)), max(6.0, min(h - 6.0, cy + sa * p_dist))
                hit = (sc == 3) and (hx <= 7.0 or hx >= w - 7.0 or hy <= 7.0 or hy >= h - 7.0)
                cwp = max(6.5, (2.0 * math.pi * min(p_dist, max(w, h) * 0.5) / sectors) * 0.80)
                col_pk = QColor(255, 255, 255, int(250 * br)) if hit else QColor.fromHsv(hue_i, 150, 255, int(245 * br))
                p.save(); p.translate(hx, hy); p.rotate(math.degrees(ang) + 90.0)
                if sc in (0, 1, 2, 3):
                    szm = 1.35 if hit else 1.0; p.setPen(Qt.PenStyle.NoPen); p.setBrush(col_pk)
                    p.drawRoundedRect(QRectF(-cwp * 0.5 * szm, -cube_h * 0.5 * szm, cwp * szm, cube_h * szm), 1.8, 1.8)
                elif sc == 4: p.setPen(Qt.PenStyle.NoPen); p.setBrush(col_pk); p.drawEllipse(QPointF(0, 0), 3.6, 3.6)
                elif sc == 5: p.setPen(QPen(col_pk, 1.8)); p.setBrush(Qt.BrushStyle.NoBrush); p.drawRect(QRectF(-3.5, -3.5, 7.0, 7.0))
                elif sc == 6: p.setPen(QPen(col_pk, 1.8)); p.setBrush(Qt.BrushStyle.NoBrush); p.drawEllipse(QPointF(0, 0), 3.6, 3.6)
                elif sc == 7: p.setPen(Qt.PenStyle.NoPen); p.setBrush(col_pk); p.drawPolygon(QPolygonF([QPointF(0, -4.5), QPointF(-4.0, 3.5), QPointF(4.0, 3.5)]))
                elif sc == 8: p.setPen(QPen(col_pk, 2.5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)); p.drawLine(QPointF(-cwp * 0.45, 0), QPointF(cwp * 0.45, 0))
                p.restore()
            self._draw_center_art(p, cx, cy, base_r, now, br)
        except Exception:
            pass


class StudioOrbDialog(QDialog):
    def __init__(self, orb: StudioOrbBackdrop, parent=None):
        super().__init__(parent); self.orb = orb; self.setWindowTitle("💠 Кругова Студійна Візуалізація (13 режимів)"); self.resize(470, 345); lay = QVBoxLayout(self)
        chk = QCheckBox("Увімкнути фонову візуалізацію позаду списку пісень"); chk.setChecked(orb.enabled); chk.toggled.connect(self._toggle_on); lay.addWidget(chk)
        lay.addWidget(QLabel("Оберіть режим (Кубики, Удар у стінки, Крапочки, Пусті фігури, Трикутники, Полоски, Стрибаючі):"))
        row_sc = QHBoxLayout(); self.cb = QComboBox(); self.cb.addItems(orb.SCENES); self.cb.setCurrentIndex(orb.scene_idx); self.cb.currentIndexChanged.connect(self._set_scene); row_sc.addWidget(self.cb, 1)
        for txt, fn in (("◀", lambda: self.cb.setCurrentIndex((self.cb.currentIndex() - 1) % len(orb.SCENES))), ("▶", lambda: self.cb.setCurrentIndex((self.cb.currentIndex() + 1) % len(orb.SCENES))), ("🎲", lambda: self.cb.setCurrentIndex(random.randrange(len(orb.SCENES))))):
            b = QPushButton(txt); b.setFixedWidth(36); b.clicked.connect(fn); row_sc.addWidget(b)
        lay.addLayout(row_sc)
        chk_art = QCheckBox("Показувати пульсуючу обкладинку альбому / радіо в центрі кола")
        chk_art.setChecked(orb.show_center_art)
        chk_art.toggled.connect(lambda v: (setattr(orb, "show_center_art", v), orb.save_cfg()))
        lay.addWidget(chk_art)
        chk_auto = QCheckBox("Автоматично змінювати режими кожні 14 сек"); chk_auto.setChecked(orb.auto_cycle); chk_auto.toggled.connect(lambda v: (setattr(orb, "auto_cycle", v), orb.save_cfg())); lay.addWidget(chk_auto)
        for title, attr, lo, hi, scale in [("Чутливість до кожного герца, басів і високих:", "sensitivity", 60, 350, 100.0), ("Яскравість світіння:", "brightness", 30, 100, 100.0), ("Щільність затемнення списку треків:", "bg_alpha", 90, 230, 1.0)]:
            lay.addWidget(QLabel(title)); sl = QSlider(Qt.Orientation.Horizontal); sl.setRange(lo, hi); sl.setValue(int(getattr(orb, attr) * scale)); sl.valueChanged.connect(lambda v, a=attr, sc=scale: self._upd(a, v / sc)); lay.addWidget(sl)
        btn_close = QPushButton("Готово"); btn_close.clicked.connect(self.accept); lay.addWidget(btn_close)
    def _set_scene(self, idx): self.orb.scene_idx = idx; self.orb.save_cfg()
    def _toggle_on(self, state):
        self.orb.set_enabled(state); p = self.parent()
        if p and hasattr(p, "btn_orb"): p.btn_orb.setChecked(state)
    def _upd(self, attr, val):
        setattr(self.orb, attr, int(val) if attr == "bg_alpha" else val)
        if attr == "bg_alpha": self.orb._apply_playlist_transparency()
        self.orb.save_cfg()
