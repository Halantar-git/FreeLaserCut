# FreeLaserCut — © 2026 fringuello79 — GPL-3.0-or-later
"""Versione 0.23.18 (Ale, 17/12): nell'anteprima del lavoro i tratti accesi a 1 pixel, come nel piano (0.23.9) e in
«Vettorizza immagine» (rapporto 1C49).

Misura del 17/12 (55 000 tratti, appena sotto il limite oltre cui l'anteprima diventa un'immagine, finestra 1280 × 800,
12 scatti della rotella): righe dritte di riempimento uguali con 1 e 1,2 pixel; tratti curvi 28–41 ms di mediana con
1,2 pixel, 10 ms con 1 pixel. Nessun blocco prima, ma la penna sottile è 3 volte più svelta e uguale al resto.
(A) penna dei tratti accesi: 1 pixel al massimo, cosmetica, colori per potenza come prima; (B) 12 scatti della rotella su
55 000 tratti curvi, a vista intera e ingrandita; (C) i tratti si vedono ancora (pixel arancio a vista intera e
ingrandita); (D) guasto voluto: con la penna da 1,2 di prima la prova B se ne accorge.
Uso: python tests/test_v2318_anteprima_penna.py
"""
import math
import os
import random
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


import numpy as np  # noqa: E402
from PySide6.QtWidgets import QApplication, QGraphicsPathItem  # noqa: E402

app = QApplication([])

from freelasercut import gcode_preview  # noqa: E402
from freelasercut.profile import MachineProfile  # noqa: E402
from freelasercut.ui import dialogs as D  # noqa: E402


def lavoro():
    """300 cerchi da 180 tratti con potenze diverse: circa 55 000 tratti curvi."""
    random.seed(1)
    lines = ["G90 G21", "M4 S0"]
    n = 0
    while n < 55000:
        cx, cy, r = random.uniform(30, 270), random.uniform(30, 270), random.uniform(3, 40)
        lines.append(f"G0 X{cx + r:.3f} Y{cy:.3f}")
        s = random.randint(100, 1000)
        for j in range(1, 181):
            a = 2 * math.pi * j / 180
            lines.append(f"G1 X{cx + r * math.cos(a):.3f} Y{cy + r * math.sin(a):.3f} S{s} F1500")
        n += 181
    return lines + ["M5"]


prof = MachineProfile(name="p", model="p", bed_x=300.0, bed_y=300.0)
pv = gcode_preview.parse(lavoro(), profile=prof)
check("0 lavoro di prova: oltre 50 000 tratti, ancora disegnati tratto per tratto (sotto il limite dell'immagine)",
      50000 < len(pv.segs) < gcode_preview.BIG, len(pv.segs))


def apri():
    dlg = D.PreviewDialog(pv, None, prof, (300.0, 300.0))
    dlg.resize(1280, 800)
    dlg.show()
    for _ in range(50):
        app.processEvents()
        time.sleep(0.01)
    return dlg


def giro(v):
    c = v.viewport().rect().center()
    out = []
    for i in range(12):
        t = time.perf_counter()
        v.zoom(1.25 if i < 6 else 0.8, c)
        v.viewport().repaint()
        app.processEvents()
        out.append((time.perf_counter() - t) * 1000)
    return out


dlg = apri()
# ------------------------------------------------------------------ A
pens = [it.pen() for items in dlg.cut_items for it in items if isinstance(it, QGraphicsPathItem)]
check("A1 tratti accesi con la penna di 1 pixel al massimo", pens and max(p.widthF() for p in pens) <= 1.0,
      sorted({p.widthF() for p in pens}))
check("A2 penna cosmetica (stesso spessore a ogni ingrandimento)", pens and all(p.isCosmetic() for p in pens))
check("A3 colori per potenza come prima (più di 5 livelli)", len({p.color().name() for p in pens}) > 5,
      len({p.color().name() for p in pens}))
tpens = [it.pen() for it in dlg.travel_items]
check("A4 trasferimenti invariati (1 pixel tratteggiati)", tpens and all(p.widthF() == 1.0 for p in tpens))

# ------------------------------------------------------------------ B
v = dlg.view
intera = giro(v)
v.zoom(8.0)
vicino = giro(v)
print(f"    vista intera (ms): {[round(x) for x in intera]}; ingrandita ×8: {[round(x) for x in vicino]}", flush=True)
check("B1 vista intera: scatto tipico sotto 40 ms (misura del 17/12: 10 ms; con 1,2 pixel 28–41)", statistics.median(intera) < 40,
      f"{statistics.median(intera):.0f} ms")
check("B2 nessuno scatto oltre 150 ms, anche ingrandito", max(intera + vicino) < 150, f"{max(intera + vicino):.0f} ms")


# ------------------------------------------------------------------ C
def arancio():
    img = v.viewport().grab().toImage().convertToFormat(v.viewport().grab().toImage().Format.Format_RGB32)
    w, h = img.width(), img.height()
    a = np.frombuffer(img.constBits(), np.uint8, img.bytesPerLine() * h).reshape(h, img.bytesPerLine() // 4, 4)[:, :w]
    b, g, r = a[..., 0].astype(int), a[..., 1].astype(int), a[..., 2].astype(int)
    return int(((r - b > 60) & (r > 80) & (g < r)).sum())


v.fit()
app.processEvents()
n_fit = arancio()
v.zoom(6.0)
app.processEvents()
n_zoom = arancio()
check("C1 a vista intera i tratti si vedono", n_fit > 2000, n_fit)
check("C2 ingrandita i tratti si vedono", n_zoom > 500, n_zoom)
dlg.close()

# ------------------------------------------------------------------ D guasto voluto
D.PreviewDialog.PEN_PX = 1.2
dlg = apri()
v = dlg.view
lenti = giro(v)
D.PreviewDialog.PEN_PX = 1.0
dlg.close()
print(f"    con la penna da 1,2 di prima (ms): {[round(x) for x in lenti]}", flush=True)
check("D1 guasto voluto (penna da 1,2): lo scatto tipico raddoppia almeno, la prova B se ne accorge",
      statistics.median(lenti) >= 2 * statistics.median(intera),
      f"{statistics.median(lenti):.0f} contro {statistics.median(intera):.0f}")

ok = sum(results)
print(f"\n{ok}/{len(results)} superati")
from _uscita import esci  # noqa: E402

esci(0 if ok == len(results) else 1)
