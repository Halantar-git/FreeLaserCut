# FreeLaserCut — © 2026 fringuello79 — GPL-3.0-or-later
"""Versione 0.23.18, rapporto FLC-20261216-2356-1C49 (Gregurio, 0.23.17): «come vado a ingrandire l'immagine con la
rotella quasi sembra che si freezi e poi ingrandisce; prima era più immediato» (rallentamento dopo due aggiornamenti).

Misura nel cloud (disegno di prova 3200 × 2400 con 1500 ellissi, finestra «Vettorizza immagine» 1400 × 900, 12 scatti
della rotella): 0.23.15 nessuno zoom; 0.23.16 (zoom nuovo) 330 ms in media, 575 al massimo; 0.23.17 (contorni più
fedeli, 3196 contorni invece di 1795) 650 ms in media, 1260 al massimo. Il tempo va tutto nel tracciato rosso: penna
cosmetica da 1,4 pixel con l'antialiasing, la strada lenta di Qt. Con 1 pixel: 5–10 ms. Il piano principale con una
foto da 4000 × 3000 non è cambiato fra la 0.23.14 e la 0.23.17 (circa 20 ms a scatto).

(A) penna del tracciato: 1 pixel al massimo, cosmetica, colore del livello come prima; (B) 12 scatti della rotella sul disegno di
prova, anche a ingrandimento 40; (C) il tracciato si vede ancora (pixel del suo colore a ogni ingrandimento) e la foto sotto
pure; (D) guasto voluto: con la penna da 1,4 di prima la prova (B) se ne accorge.
Uso: python tests/test_v2318_vettorizza_zoom.py
"""
import os
import statistics
import sys
import tempfile
import time

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
TMP = tempfile.mkdtemp()
os.environ["APPDATA"] = TMP
os.environ["XDG_CONFIG_HOME"] = TMP
os.environ["FLC_SETTINGS_INI"] = os.path.join(tempfile.mkdtemp(), "prova.ini")
for _k in ("FLC_NO_DIALOGS", "FLC_NO_FIRST_RUN", "FLC_NO_UPDATE"):
    os.environ[_k] = "1"
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tests"))
results = []


def check(name, cond, info=""):
    results.append(bool(cond))
    print(("  OK  " if cond else "  KO  ") + name, info if not cond else "", flush=True)


import cv2  # noqa: E402
import numpy as np  # noqa: E402
from PIL import Image  # noqa: E402
from PySide6.QtCore import QPointF  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

app = QApplication([])

from freelasercut.core.document import ImageShape  # noqa: E402
from freelasercut.ui import dialogs_trace as DT  # noqa: E402


def disegno():
    """Disegno a tratto con tante zone chiuse, come un'immagine da «colorare area per area»."""
    rng = np.random.default_rng(3)
    img = np.full((2400, 3200), 255, np.uint8)
    for _ in range(1500):
        c = (int(rng.integers(0, 3200)), int(rng.integers(0, 2400)))
        ax = (int(rng.integers(5, 60)), int(rng.integers(5, 60)))
        cv2.ellipse(img, c, ax, float(rng.integers(0, 180)), 0, 360, 0, int(rng.integers(1, 4)))
    return Image.fromarray(img, "L")


sh = ImageShape()
sh.w, sh.h = 320.0, 240.0
dlg = DT.TraceDialog(sh, disegno())
dlg.resize(1400, 900)
dlg.show()
view = [x for x in dlg.findChildren(DT.QWidget) if isinstance(x, DT._View)][0]
t0 = time.time()
while view.path is None and time.time() - t0 < 60:
    app.processEvents()
    time.sleep(0.01)
for _ in range(20):
    app.processEvents()
check("0 il tracciato di prova è pronto e grande (più di 2000 contorni)",
      view.path is not None and sum(1 for i in range(view.path.elementCount())
                                    if view.path.elementAt(i).type == view.path.elementAt(0).type) > 2000)

# ------------------------------------------------------------------ A penna usata davvero nel disegno
pens = []
_Painter = DT.QPainter


class SpiaPainter(_Painter):
    def setPen(self, pen):
        pens.append(pen)
        return super().setPen(pen)


DT.QPainter = SpiaPainter
view.repaint()
DT.QPainter = _Painter
red = [p for p in pens if p.color() == view.color]
check("A1 tracciato disegnato con la penna di 1 pixel al massimo", red and max(p.widthF() for p in red) <= 1.0,
      [p.widthF() for p in red])
check("A2 la penna resta cosmetica (stesso spessore a ogni ingrandimento)", red and all(p.isCosmetic() for p in red))
check("A3 colore di sempre: quello del livello scelto", len(red) == 1, view.color.name())


def giro(zmax=None):
    """12 scatti della rotella (6 avanti, 6 indietro) intorno al centro; con zmax si parte da lì."""
    view.reset_view()
    c = QPointF(view.width() / 2, view.height() / 2)
    if zmax:
        view.set_zoom(zmax / 1.25 ** 6, c)
    out = []
    for i in range(12):
        t = time.perf_counter()
        view.set_zoom(view.zoom * (1.25 if i < 6 else 0.8), c)
        view.repaint()
        app.processEvents()
        out.append((time.perf_counter() - t) * 1000)
    return out


# ------------------------------------------------------------------ B
passi = giro()
print(f"    scatti della rotella (ms): {[round(x) for x in passi]}", flush=True)
check("B1 nessuno scatto oltre 150 ms (0.23.17: fino a 1260)", max(passi) < 150, f"{max(passi):.0f} ms")
check("B2 scatto tipico sotto 60 ms (0.23.17: 650)", statistics.median(passi) < 60, f"{statistics.median(passi):.0f} ms")
vicino = giro(40.0)
print(f"    vicino a 40 volte (ms): {[round(x) for x in vicino]}", flush=True)
check("B3 anche ingrandito fino a 40 volte, nessuno scatto oltre 150 ms", max(vicino) < 150, f"{max(vicino):.0f} ms")


# ------------------------------------------------------------------ C si vede ancora tutto
def rossi_e_foto():
    img = view.grab().toImage().convertToFormat(view.grab().toImage().Format.Format_RGB32)
    w, h = img.width(), img.height()
    a = np.frombuffer(img.constBits(), np.uint8, img.bytesPerLine() * h).reshape(h, img.bytesPerLine() // 4, 4)[:, :w]
    b, g, r = a[..., 0].astype(int), a[..., 1].astype(int), a[..., 2].astype(int)
    col = view.color
    vicino = (abs(r - col.red()) + abs(g - col.green()) + abs(b - col.blue())) < 90
    rosso = int((vicino & ((abs(r - g) > 40) | (abs(g - b) > 40))).sum())
    grigio = int(((abs(r - g) < 8) & (abs(g - b) < 8) & (r < 240) & (r > 60)).sum())
    return rosso, grigio


for z in (1.0, 6.0, 40.0):
    view.set_zoom(z, QPointF(view.width() / 2, view.height() / 2))
    rosso, grigio = rossi_e_foto()
    check(f"C1 ingrandimento {z:g}: il tracciato si vede", rosso > 200, rosso)
    check(f"C2 ingrandimento {z:g}: la foto si vede sotto", grigio > 200, grigio)
view.reset_view()

# ------------------------------------------------------------------ D guasto voluto
DT._View.PEN_PX = 1.4
lenti = giro()
DT._View.PEN_PX = 1.0
print(f"    con la penna da 1,4 di prima (ms): {[round(x) for x in lenti]}", flush=True)
check("D1 guasto voluto (penna da 1,4 come nella 0.23.17): la prova B se ne accorge",
      max(lenti) >= 150 or statistics.median(lenti) >= 60, f"{max(lenti):.0f} ms")
check("D2 e la differenza è grande (almeno 5 volte sullo scatto tipico)",
      statistics.median(lenti) >= 5 * statistics.median(passi),
      f"{statistics.median(lenti):.0f} contro {statistics.median(passi):.0f}")

dlg.close()
ok = sum(results)
print(f"\n{ok}/{len(results)} superati")
from _uscita import esci  # noqa: E402

esci(0 if ok == len(results) else 1)
