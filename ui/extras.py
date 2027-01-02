import os, subprocess, math
from PyQt6.QtGui import QPixmap, QPainter, QColor, QPen, QBrush, QRadialGradient
from PyQt6.QtCore import Qt, QPointF

def draw_neon_speaker(size=260, accent="#ff8800"):
    pm = QPixmap(size, size)
    pm.fill(QColor("#0d1016"))
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    cx, cy = size / 2.0, size / 2.0
    c_acc = QColor(accent)

    grad = QRadialGradient(cx, cy, size * 0.48)
    g1 = QColor(c_acc); g1.setAlpha(75)
    g2 = QColor(c_acc); g2.setAlpha(15)
    grad.setColorAt(0.0, g1)
    grad.setColorAt(0.65, g2)
    grad.setColorAt(1.0, QColor(13, 16, 22, 0))
    p.setBrush(QBrush(grad))
    p.setPen(Qt.PenStyle.NoPen)
    p.drawEllipse(QPointF(cx, cy), size * 0.48, size * 0.48)

    r_outer = size * 0.37
    p.setBrush(QColor("#141923"))
    p.setPen(QPen(c_acc, max(2.0, size * 0.018)))
    p.drawEllipse(QPointF(cx, cy), r_outer, r_outer)

    p.setBrush(c_acc)
    p.setPen(Qt.PenStyle.NoPen)
    for i in range(6):
        ang = math.radians(i * 60 + 30)
        sx = cx + math.cos(ang) * (r_outer * 0.86)
        sy = cy + math.sin(ang) * (r_outer * 0.86)
        p.drawEllipse(QPointF(sx, sy), max(1.5, size * 0.012), max(1.5, size * 0.012))

    r_cone = size * 0.25
    c_mid = QColor(c_acc); c_mid.setAlpha(150)
    p.setBrush(QColor("#0b0e14"))
    p.setPen(QPen(c_mid, max(1.5, size * 0.012)))
    p.drawEllipse(QPointF(cx, cy), r_cone, r_cone)

    r_cap = size * 0.105
    cap_grad = QRadialGradient(cx - r_cap * 0.3, cy - r_cap * 0.3, r_cap * 1.4)
    c_hi = QColor(c_acc).lighter(145)
    cap_grad.setColorAt(0.0, c_hi)
    cap_grad.setColorAt(0.7, c_acc)
    cap_grad.setColorAt(1.0, QColor("#181c24"))
    p.setBrush(QBrush(cap_grad))
    p.setPen(QPen(QColor("#ffffff"), max(1.0, size * 0.006)))
    p.drawEllipse(QPointF(cx, cy), r_cap, r_cap)

    p.end()
    return pm

def extract_cover(uri, accent="#ff8800"):
    try:
        tmp = "/tmp/my_maks_cover.jpg"
        if os.path.exists(tmp): os.remove(tmp)
        if os.path.isfile(uri):
            subprocess.run(
                ["ffmpeg", "-y", "-i", uri, "-an", "-vcodec", "mjpeg", "-frames:v", "1", tmp],
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
            )
            if os.path.exists(tmp) and os.path.getsize(tmp) > 100:
                return QPixmap(tmp).scaled(260, 260, Qt.AspectRatioMode.KeepAspectRatioByExpanding, Qt.TransformationMode.SmoothTransformation)
    except Exception:
        pass
    return draw_neon_speaker(260, accent)

def export_m3u(path, items):
    with open(path, "w", encoding="utf-8") as f:
        f.write("#EXTM3U\n")
        for it in items:
            f.write(f"#EXTINF:-1,{it['title']}\n{it['uri']}\n")

def import_m3u(path):
    res = []
    if not os.path.exists(path): return res
    title = None
    for line in open(path, encoding="utf-8", errors="ignore"):
        line = line.strip()
        if not line: continue
        if line.startswith("#EXTINF:"):
            title = line.split(",", 1)[-1].strip()
        elif not line.startswith("#"):
            res.append({"title": title or os.path.basename(line), "uri": line})
            title = None
    return res
