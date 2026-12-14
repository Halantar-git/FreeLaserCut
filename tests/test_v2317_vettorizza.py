# FreeLaserCut — © 2026 fringuello79 — GPL-3.0-or-later
"""Versione 0.23.17 — «Vettorizza immagine», modo contorno: lettere dritte e tratti fini (Ale, 12/12/2026, con la
stessa immagine vettorizzata da FreeLaserCut e da un altro programma: «c'è da lavorarci»).

Dalla 0.23.17 il contorno si legge dall'immagine in grigio dentro il pixel, le macchie si tolgono per area, gli
spigoli veri si rimettono a punta e fra uno spigolo e l'altro si adattano poche curve (core/trace.py).

A. bordo al sotto-pixel (contours_subpixel): posizione, area, fori, quadretti a sella, bordo dell'immagine;
B. curve adattate (_fit): entro la tolleranza, poche, uguali con e senza numba;
C. disegno di prova con il vero accanto (lettere grasse, cerchio, tratteggio da 0,15 e 0,25 mm): scarto dal vero,
   tratti sottili tenuti, nodi, spigoli a punta, nessun incrocio con sé stesso; immagine sfumata, bianco/nero secco,
   JPEG; 1000 e 500 punti; confronto con i numeri della 0.23.16;
D. regolazioni: dettaglio, macchie, inverti, zona, stesso risultato due volte, tempi; foto → vettori ancora viva;
E. finestra «Vettorizza immagine» (Classica o Banco);
X. guasti messi apposta.
Uso: python tests/test_v2317_vettorizza.py [classica|banco]
"""
import math
import os
import sys
import tempfile
import time

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
TMP = tempfile.mkdtemp()
for _k in ("APPDATA", "XDG_CONFIG_HOME", "HOME"):
    os.environ[_k] = TMP
os.environ["FLC_SETTINGS_INI"] = os.path.join(TMP, "prova.ini")
os.environ["FLC_UI"] = "banco" if "banco" in sys.argv else "classica"
os.environ["FLC_LANG"] = "it"
for _k in ("FLC_NO_DIALOGS", "FLC_NO_FIRST_RUN", "FLC_NO_UPDATE"):
    os.environ[_k] = "1"
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tests"))
UI = os.environ["FLC_UI"]
results = []


def check(name, cond, info=""):
    results.append(bool(cond))
    print(("  OK  " if cond else "  KO  ") + f"[{UI}] " + name, info if not cond else "", flush=True)


import cv2  # noqa: E402
import numpy as np  # noqa: E402
from PySide6.QtCore import QPointF, QRectF, Qt  # noqa: E402
from PySide6.QtGui import QColor, QImage, QPainter, QPainterPath, QPainterPathStroker, QTransform  # noqa: E402
from PySide6.QtWidgets import QApplication, QMessageBox  # noqa: E402

app = QApplication([])
QMessageBox.question = staticmethod(lambda *a, **k: QMessageBox.Yes)
QMessageBox.warning = staticmethod(lambda *a, **k: QMessageBox.Ok)
QMessageBox.information = staticmethod(lambda *a, **k: QMessageBox.Ok)

from freelasercut.core import photo, trace as T  # noqa: E402
from freelasercut.core import trim  # noqa: E402
from freelasercut.core.document import Document, PathShape  # noqa: E402


def sottotracciati(path):
    return sum(1 for i in range(path.elementCount()) if path.elementAt(i).type == QPainterPath.MoveToElement)


# ------------------------------------------------------------------ A: bordo al sotto-pixel
def disco(n, cx, cy, r, ss=8):
    """Disco sfumato come lo vede un sensore: ogni pixel vale la parte coperta (campionata ss × ss)."""
    yy, xx = np.mgrid[0:n * ss, 0:n * ss]
    m = ((xx + 0.5) / ss - 0.5 - cx) ** 2 + ((yy + 0.5) / ss - 0.5 - cy) ** 2 <= r * r
    return m.reshape(n, ss, n, ss).mean(axis=(1, 3))


img = disco(64, 30.37, 33.81, 20.0)
lp = T.contours_subpixel(img, 0.5)
rad = np.hypot(lp[0][:, 0] - 30.37, lp[0][:, 1] - 33.81) if lp else np.zeros(1)
check("A1 disco sfumato con il centro fra i pixel: un contorno solo, ogni punto a meno di 0,2 pixel dal cerchio vero "
      "(in media meno di 0,05)", len(lp) == 1 and float(np.abs(rad - 20.0).max()) < 0.2
      and float(np.abs(rad - 20.0).mean()) < 0.05, (len(lp), float(np.abs(rad - 20.0).max()), float(np.abs(rad - 20.0).mean())))
check("A2 …e l'area è quella (entro lo 0,2 %)", lp and abs(abs(T._area(lp[0])) - math.pi * 400) / (math.pi * 400) < 0.002,
      abs(T._area(lp[0])) if lp else None)
pix = cv2.findContours((img > 0.5).astype(np.uint8), cv2.RETR_LIST, cv2.CHAIN_APPROX_NONE)[0][0].reshape(-1, 2)
err_pix = float(np.abs(np.hypot(pix[:, 0] - 30.37, pix[:, 1] - 33.81) - 20.0).max())
check("A3 il contorno sui pixel (com'era prima) sbaglia di più di mezzo pixel", err_pix > 0.6, err_pix)
edge = np.zeros((20, 40))
edge[:, :17] = 1.0
edge[:, 17] = 0.3  # il bordo vero è a 0,3 pixel dentro la colonna 17: x = 16,5 + 0,3 … letto in linea retta 16,9
lp = T.contours_subpixel(edge, 0.5)
xs = lp[0][:, 0]
riga = lp[0][(lp[0][:, 1] > 2) & (lp[0][:, 1] < 17) & (xs > 10)]
check("A4 bordo dritto a metà di un pixel: il contorno passa dove il grigio vale la soglia (16,71 ± 0,01)",
      len(lp) == 1 and len(riga) > 5 and float(np.abs(riga[:, 0] - (16 + 0.5 / 0.7)).max()) < 0.01,
      riga[:3] if len(riga) else lp)
ring = disco(64, 32, 32, 22) - disco(64, 32, 32, 9)
lp = T.contours_subpixel(ring, 0.5)
check("A5 anello: due contorni (il foro è un contorno a sé), area giusta entro lo 0,5 %",
      len(lp) == 2 and abs(abs(abs(T._area(lp[0])) - abs(T._area(lp[1]))) - math.pi * (484 - 81)) < 0.005 * math.pi * 403,
      [abs(T._area(x)) for x in lp])
sella = np.zeros((6, 6))
sella[2, 2] = sella[3, 3] = 1.0
check("A6 due pixel in diagonale su fondo bianco: restano due pezzi staccati (la media dei quattro è sotto la soglia)",
      len(T.contours_subpixel(sella, 0.5)) == 2)
sella[2, 3] = sella[3, 2] = 0.4
check("A7 …con gli altri due grigi scuri sono un pezzo solo (la media è sopra)",
      len(T.contours_subpixel(sella, 0.5)) == 1)
tutto = T.contours_subpixel(np.ones((10, 14)), 0.5)
check("A8 immagine tutta nera: un contorno chiuso lungo il bordo, area = quella dell'immagine",
      len(tutto) == 1 and abs(abs(T._area(tutto[0])) - 140) < 2.0, [abs(T._area(x)) for x in tutto])
check("A9 immagine tutta bianca, o tutta uguale: nessun contorno, nessun errore",
      T.contours_subpixel(np.zeros((8, 8)), 0.5) == [] and T.contours_subpixel(np.full((8, 8), 0.5), 0.5) == [])
rng = np.random.default_rng(7)
caso = cv2.GaussianBlur(rng.random((200, 260)).astype(np.float32), (0, 0), 4.0)
caso = (caso - caso.min()) / (caso.max() - caso.min())
loops = T.contours_subpixel(caso, 0.5)
tela = np.zeros((200 * 8, 260 * 8), np.uint8)  # riempimento pari/dispari di tutti i contorni, 8 volte più fitto
cv2.fillPoly(tela, [np.round((x + 0.5) * 8).astype(np.int32) for x in loops], 1)
piena = float(tela.sum()) / 64.0
check("A10 macchie a caso: tutti i contorni sono chiusi e l'area scura (riempita pari/dispari) torna con quella dei "
      "pixel entro l'1 %", len(loops) > 5 and all(len(x) >= 3 for x in loops)
      and abs(piena - float((caso > 0.5).sum())) < 0.01 * float((caso > 0.5).sum()),
      (len(loops), piena, float((caso > 0.5).sum())))
puro = getattr(T._walk, "py_func", None)
if puro is not None:  # con numba: la stessa funzione senza numba deve dare gli stessi contorni
    vera = T._walk
    T._walk = puro
    piano = T.contours_subpixel(caso[:60, :80], 0.5)
    T._walk = vera
    veloce = T.contours_subpixel(caso[:60, :80], 0.5)
    check("A11 senza numba i contorni sono gli stessi", len(piano) == len(veloce)
          and all(np.array_equal(a, b) for a, b in zip(piano, veloce)))

# ------------------------------------------------------------------ B: curve adattate
ang = np.linspace(0, 2 * math.pi, 400, endpoint=False)
cerchio = np.stack([50 + 40 * np.cos(ang), 50 + 40 * np.sin(ang)], 1)
start, segs = T.fit_outline(cerchio, 0.1, smooth_px=0.0)


def raggi(start, segs, cx, cy):
    """Distanza dal centro dei punti del tracciato (start, segs), campionato fitto."""
    out = []
    cur = np.asarray(start, float)
    u = np.linspace(0, 1, 60)
    for c1, c2, end in segs:
        pts = cur + (np.asarray(end) - cur) * u[:, None] if c1 is None else T._bez(np.array([cur, c1, c2, end]), u)
        out.append(np.hypot(pts[:, 0] - cx, pts[:, 1] - cy))
        cur = np.asarray(end, float)
    return np.concatenate(out)


rr = raggi(start, segs, 50, 50)
check("B1 cerchio di raggio 40 (tolleranza 0,1): non più di 8 curve, nessun tratto dritto, e la curva resta a meno "
      "di 0,1 dal cerchio", 2 <= len(segs) <= 8 and all(c1 is not None for c1, _c2, _e in segs)
      and float(np.abs(rr - 40).max()) < 0.1 and np.allclose(segs[-1][2], start), (len(segs), float(np.abs(rr - 40).max())))
r2 = np.random.default_rng(3)
diversi, peggio, tratti = 0, 0.0, 0
for caso_n in range(200):
    n = int(r2.integers(3, 300))
    t = np.sort(r2.random(n)) * r2.uniform(1, 12)
    kind = caso_n % 4
    if kind == 0:
        P = np.stack([np.cos(t) * 30 + r2.normal(0, .15, n), np.sin(t) * 20 + r2.normal(0, .15, n)], 1)
    elif kind == 1:
        P = np.stack([t * 20, np.sin(t * 2) * 5 + r2.normal(0, .3, n)], 1)
    elif kind == 2:
        P = np.cumsum(r2.normal(0, 1, (n, 2)), 0)
    else:
        P = np.stack([t * 10, t * 3 + r2.normal(0, .02, n)], 1)
    if caso_n % 17 == 0:
        P[-1] = P[0]
    t0, t1 = T._end_dirs(P, 2)
    tol2 = float(r2.choice([0.05, 0.3, 1.0, 4.0])) ** 2
    a, b = [], []
    T._fit_py(P, t0, t1, tol2, a)
    T._fit(P, t0, t1, tol2, b)
    if len(a) != len(b) or any((x[0] is None) != (y[0] is None) for x, y in zip(a, b)):
        diversi += 1
        continue
    for (x1, x2, x3), (y1, y2, y3) in zip(a, b):
        d = float(np.abs(np.asarray(x3) - np.asarray(y3)).max())
        if x1 is not None:
            d = max(d, float(np.abs(x1 - y1).max()), float(np.abs(x2 - y2).max()))
        peggio = max(peggio, d)
        tratti += 1
    # ogni tratto finisce su un punto dato e l'ultimo sull'ultimo punto
    if not np.allclose(np.asarray(b[-1][2]), P[-1]):
        diversi += 1
check("B2 200 tratti a caso (archi, onde, scarabocchi, rette, anelli): con numba e senza le curve sono le stesse "
      "(entro 1e-9) e arrivano all'ultimo punto", diversi == 0 and peggio < 1e-9 and tratti > 2000,
      (diversi, peggio, tratti))
retta = np.stack([np.linspace(0, 100, 60), np.linspace(0, 30, 60)], 1)
out = []
T._fit(retta, *T._end_dirs(retta, 2), 0.04, out)
check("B3 punti in fila: un solo tratto dritto", len(out) == 1 and out[0][0] is None, out)


# ------------------------------------------------------------------ C: disegno di prova con il vero accanto
W_MM = 80.0
GT_PX = 60.0


def disegno():
    """Il disegno di prova, in mm (Y giù), fatto solo di geometria (niente caratteri: su ogni computer è identico):
    «lettere» grasse alte 8 mm con il tratto da 1,6 mm (A con il foro, V, O, C, L, E, punto esclamativo), un cerchio
    a tratto da 0,6 mm, una bocca, due occhi, un tratteggio da 0,15 e 0,25 mm e un quadrato girato di 20°.
    -> due tracciati: le lettere (pari/dispari: i fori sono fori) e i tratti (che si sovrappongono: pieno dove passa
    almeno un tratto). Niente unioni o sottrazioni di Qt: spezzano le curve in lati dritti."""
    let = QPainterPath()
    let.setFillRule(Qt.OddEvenFill)
    p = QPainterPath()
    p.setFillRule(Qt.WindingFill)

    def tratto(path, w, cap=Qt.RoundCap):
        s = QPainterPathStroker()
        s.setWidth(w)
        s.setCapStyle(cap)
        s.setJoinStyle(Qt.RoundJoin)
        return s.createStroke(path)

    def poligono(pts, x0, y0):
        q = QPainterPath()
        q.moveTo(x0 + pts[0][0], y0 + pts[0][1])
        for x, y in pts[1:]:
            q.lineTo(x0 + x, y0 + y)
        q.closeSubpath()
        return q

    y = 14.0  # in alto le lettere: da y a y + 8
    a_fuori = poligono([(0, 8), (2.6, 0), (4.4, 0), (7, 8), (5.3, 8), (4.75, 6.2), (2.25, 6.2), (1.7, 8)], 5, y)
    a_foro = poligono([(2.7, 4.7), (4.3, 4.7), (3.5, 2.0)], 5, y)
    let.addPath(a_fuori)
    let.addPath(a_foro)
    let.addPath(poligono([(0, 0), (1.7, 0), (3.5, 5.9), (5.3, 0), (7, 0), (4.4, 8), (2.6, 8)], 13.5, y))
    let.addEllipse(QRectF(22, y, 7, 8))
    let.addEllipse(QRectF(23.6, y + 1.6, 3.8, 4.8))
    c = QPainterPath()
    c.arcMoveTo(QRectF(31.3, y + 0.8, 5.4, 6.4), 45)
    c.arcTo(QRectF(31.3, y + 0.8, 5.4, 6.4), 45, 270)
    p.addPath(tratto(c, 1.6, Qt.FlatCap))
    let.addPath(poligono([(0, 0), (1.6, 0), (1.6, 6.4), (5, 6.4), (5, 8), (0, 8)], 39.5, y))
    let.addPath(poligono([(0, 0), (5, 0), (5, 1.6), (1.6, 1.6), (1.6, 3.2), (4.4, 3.2), (4.4, 4.8), (1.6, 4.8),
                          (1.6, 6.4), (5, 6.4), (5, 8), (0, 8)], 46.5, y))
    let.addPath(poligono([(0, 0), (1.8, 0), (1.5, 5.6), (0.3, 5.6)], 54, y))
    let.addEllipse(QPointF(54.9, y + 7.1), 0.9, 0.9)
    c = QPainterPath()
    c.addEllipse(QRectF(22, 38, 36, 34))
    p.addPath(tratto(c, 0.6))
    for i in range(14):
        h = QPainterPath()
        h.moveTo(26 + i * 2.2, 66)
        h.quadTo(27 + i * 2.2, 69, 26.5 + i * 2.2, 72)
        p.addPath(tratto(h, 0.25 if i % 2 else 0.15))
    o = QPainterPath()
    o.moveTo(30, 52)
    o.cubicTo(36, 60, 44, 60, 50, 52)
    p.addPath(tratto(o, 0.4))
    e = QPainterPath()
    e.addEllipse(QPointF(34, 48), 2.2, 3.0)
    e.addEllipse(QPointF(46, 48), 2.2, 3.0)
    p.addPath(e)
    q = QPainterPath()  # un quadrato girato di 20°: spigoli da ritrovare
    q.addRect(QRectF(-4, -4, 8, 8))
    let.addPath(QTransform().translate(68, 50).rotate(20).map(q))
    return [let, p]


def raster(paths, pxmm, side_mm=W_MM, aa=True):
    n = int(round(side_mm * pxmm))
    im = QImage(n, n, QImage.Format_Grayscale8)
    im.fill(255)
    g = QPainter(im)
    g.setRenderHint(QPainter.Antialiasing, aa)
    g.scale(pxmm, pxmm)
    g.setPen(Qt.NoPen)
    g.setBrush(QColor(0, 0, 0))
    for path in (paths if isinstance(paths, list) else [paths]):
        g.drawPath(path)
    g.end()
    a = np.frombuffer(im.constBits(), np.uint8).reshape(n, im.bytesPerLine())[:, :n].copy()
    return 1.0 - a / 255.0


D = disegno()
VERO = raster(D, GT_PX) > 0.5
PERIMETRO = sum(cv2.arcLength(c, True) for c in
                cv2.findContours(VERO.astype(np.uint8), cv2.RETR_LIST, cv2.CHAIN_APPROX_NONE)[0]) / GT_PX
SOTTILI = np.zeros_like(VERO)  # la zona del tratteggio sottile, sotto il bordo del cerchio
SOTTILI[int(66.6 * GT_PX):int(73.5 * GT_PX), int(24 * GT_PX):int(58 * GT_PX)] = True
SOTTILI &= VERO
BORDO_VERO = cv2.distanceTransform(
    (~cv2.Canny(VERO.astype(np.uint8) * 255, 50, 150).astype(bool)).astype(np.uint8), cv2.DIST_L2, 3)
SPIGOLI = [QTransform().translate(68, 50).rotate(20).map(QPointF(x, y)) for x, y in ((-4, -4), (4, -4), (4, 4), (-4, 4))]


def giu(path):
    """Tracciato in mm locali (Y su) -> Y giù, pari/dispari, come il disegno."""
    q = QTransform(1, 0, 0, -1, 0, W_MM).map(path)
    q.setFillRule(Qt.OddEvenFill)
    return q


def misura(path):
    """-> (scarto medio dal vero in µm, 95 % dei bordi entro … µm, parte dei tratti sottili tenuta)"""
    r = raster(giu(path), GT_PX) > 0.5
    medio = 1000.0 * float(np.logical_xor(r, VERO).sum()) / GT_PX ** 2 / PERIMETRO
    er = cv2.Canny(r.astype(np.uint8) * 255, 50, 150).astype(bool)
    p95 = 1000.0 * float(np.percentile(BORDO_VERO[er], 95)) / GT_PX if er.any() else 9e9
    return medio, p95, float((r & SOTTILI).sum()) / float(SOTTILI.sum())


def spigoli_lontani(path):
    """Di quanto (µm) il bordo del tracciato passa lontano da ognuno dei 4 spigoli veri del quadrato girato: uno
    spigolo arrotondato lascia il vertice fuori dal tracciato."""
    pts = []
    for poly in giu(path).toSubpathPolygons():
        pp = np.array([(q_.x(), q_.y()) for q_ in poly])
        for a_, b_ in zip(pp[:-1], pp[1:]):
            n_ = max(2, int(np.hypot(*(b_ - a_)) / 0.004))
            pts.append(a_ + (b_ - a_) * np.linspace(0, 1, n_)[:, None])
    pts = np.vstack(pts)
    return [1000.0 * float(np.hypot(pts[:, 0] - s_.x(), pts[:, 1] - s_.y()).min()) for s_ in SPIGOLI]


def incroci(path):
    doc = Document()
    v = PathShape(path)
    doc.shapes.append(v)
    return sum(len(c) for c in trim.Trimmer(doc, v, {}).cuts)


IMG = {}
for pxmm in (12.5, 6.25):
    dark = raster(D, pxmm)
    jp = cv2.imdecode(cv2.imencode(".jpg", ((1 - dark) * 255).astype(np.uint8), [cv2.IMWRITE_JPEG_QUALITY, 35])[1], 0)
    IMG[(pxmm, "sfumata")] = dark
    IMG[(pxmm, "bianco/nero secco")] = (dark > 0.5).astype(np.float32)
    IMG[(pxmm, "JPEG di bassa qualità")] = 1.0 - jp.astype(np.float32) / 255.0
# limiti: (scarto medio µm, 95 % dei bordi entro µm, tratti sottili tenuti, nodi). Misurati il 12/12/2026:
#   1000 punti: sfumata 15 / 48 / 95 % / 185 nodi; bianco/nero secco 30 / 64 / 99 % / 231; JPEG 17 / 55 / 95 % / 183
#    500 punti: sfumata 19 / 62 / 95 % / 175;       bianco/nero secco 32 / 80 / 91 % / 298; JPEG 21 / 62 / 95 % / 184
# La 0.23.16 sullo stesso disegno, stesse regolazioni: 1000 punti 53 µm / 111 µm / 66 % / 227 nodi, spigoli a 128 µm
# dal vero, 2 incroci con sé stesso; 500 punti 60 µm / 127 µm / 59 % / 235 nodi, 7 incroci.
LIMITI = {(12.5, "sfumata"): (20, 60, 0.90, 300), (12.5, "bianco/nero secco"): (40, 80, 0.90, 400),
          (12.5, "JPEG di bassa qualità"): (24, 68, 0.90, 300), (6.25, "sfumata"): (26, 76, 0.90, 300),
          (6.25, "bianco/nero secco"): (40, 96, 0.85, 500), (6.25, "JPEG di bassa qualità"): (28, 76, 0.90, 300)}
RIS = {}
for (pxmm, tipo), dark in IMG.items():
    path, info = T.trace(dark, W_MM, W_MM, "outline")
    m = misura(path)
    RIS[(pxmm, tipo)] = (path, info, m)
    lim = LIMITI[(pxmm, tipo)]
    nome = f"{int(round(W_MM * pxmm))} punti, {tipo}"
    check(f"C1 {nome}: scarto medio dal disegno vero ≤ {lim[0]} µm e 95 % dei bordi entro {lim[1]} µm",
          m[0] <= lim[0] and m[1] <= lim[1], (round(m[0], 1), round(m[1], 1)))
    check(f"C2 {nome}: tratti sottili (0,15 e 0,25 mm) tenuti almeno al {int(lim[2] * 100)} %", m[2] >= lim[2],
          round(m[2], 3))
    check(f"C3 {nome}: non più di {lim[3]} nodi, e tutti i tracciati chiusi", info["nodes"] <= lim[3]
          and info["curves"] == sottotracciati(path) and info["curves"] >= 12, info)
path, info, m = RIS[(12.5, "sfumata")]
check("C4 meglio della 0.23.16 con le stesse regolazioni: scarto meno della metà (era 53 µm), tratti sottili dal "
      "66 % a più del 90 %, e non più nodi (erano 227)", m[0] < 26.4 and m[2] > 0.90 and info["nodes"] <= 227,
      (m, info["nodes"]))
check("C5 i quattro spigoli del quadrato girato sono a punta: il bordo passa a meno di 15 µm dal vertice vero (con la "
      "0.23.16: 128 µm)", max(spigoli_lontani(path)) < 15.0, spigoli_lontani(path))
check("C6 il tracciato non si incrocia mai con sé stesso, a 1000 e a 500 punti (con la 0.23.16: 2 e 7 incroci)",
      incroci(path) == 0 and incroci(RIS[(6.25, "sfumata")][0]) == 0, (incroci(path), incroci(RIS[(6.25, "sfumata")][0])))
b = path.boundingRect()
check("C7 il tracciato sta dentro l'immagine", b.left() >= -0.01 and b.top() >= -0.01 and b.right() <= W_MM + 0.01
      and b.bottom() <= W_MM + 0.01, b)
check("C8 a 500 punti gli spigoli del quadrato sono ancora a punta (entro 30 µm)",
      max(spigoli_lontani(RIS[(6.25, "sfumata")][0])) < 30.0, spigoli_lontani(RIS[(6.25, "sfumata")][0]))

# ------------------------------------------------------------------ D: regolazioni
dark = IMG[(12.5, "sfumata")]
serie = [T.trace(dark, W_MM, W_MM, "outline", detail=d) for d in (0.2, 0.6, 1.0)]
scarti = [misura(p)[0] for p, _i in serie]
check("D1 «Dettaglio»: più dettaglio, più nodi e meno scarto (al massimo: meno di 10 µm)", serie[0][1]["nodes"]
      < serie[1][1]["nodes"] < serie[2][1]["nodes"] and scarti[0] > scarti[1] > scarti[2] and scarti[2] < 10.0,
      ([i["nodes"] for _p, i in serie], [round(s, 1) for s in scarti]))
mac = np.zeros((200, 300), np.float32)
mac[50:150, 40:100] = 1.0  # forma grande
mac[20:22, 200:202] = 1.0  # macchia di 2 × 2 pixel (0,2 mm a 10 punti/mm)
mac[100:160, 250:252] = 1.0  # tratto lungo e sottile: 0,2 × 6 mm
p0, i0 = T.trace(mac, 30.0, 20.0, "outline", min_size_mm=0.0)
p3, i3 = T.trace(mac, 30.0, 20.0, "outline", min_size_mm=0.3)
riga = QRectF(24.8, 20.0 - 16.2, 0.6, 6.4)  # dov'è il tratto sottile (Y su)
check("D2 «Ignora macchie» 0,30 mm: la macchiolina sparisce, il tratto lungo e sottile resta (prima spariva anche "
      "quello)", i0["curves"] == 3 and i3["curves"] == 2 and p3.intersects(riga), (i0, i3))
pn, _i = T.trace(dark, W_MM, W_MM, "outline", threshold=0.5)
pi_, _i = T.trace(dark, W_MM, W_MM, "outline", threshold=0.5, invert=True, min_size_mm=0.0)


def area_piena(path):
    return float((raster(giu(path), 20.0) > 0.5).sum()) / 400.0


check("D3 «Inverti»: zone chiare e zone scure insieme fanno tutta l'immagine (entro lo 0,5 %)",
      abs(area_piena(pn) + area_piena(pi_) - W_MM * W_MM) < 0.005 * W_MM * W_MM,
      (area_piena(pn), area_piena(pi_)))
pa, ia = T.trace(dark, W_MM, W_MM, "outline")
check("D4 stesso risultato due volte", pa == RIS[(12.5, "sfumata")][0])
T._NUMBA, era = False, T._NUMBA
ps, _i = T.trace(dark, W_MM, W_MM, "outline")
T._NUMBA = era
diff = max(max(abs(ps.elementAt(i).x - pa.elementAt(i).x), abs(ps.elementAt(i).y - pa.elementAt(i).y))
           for i in range(pa.elementCount())) if ps.elementCount() == pa.elementCount() else 9e9
check("D5 senza numba il tracciato è lo stesso (entro un milionesimo di mm)", diff < 1e-6, diff)
pz, iz = T.trace(dark, W_MM, W_MM, "outline", area=(60.0, 20.0, 78.0, 40.0))  # la zona con il quadrato (Y su)
bz = pz.boundingRect()
check("D6 «Solo una zona»: i tracciati stanno nella zona e il quadrato è al suo posto",
      iz["curves"] >= 1 and bz.left() >= 59.99 and bz.right() <= 78.01 and bz.top() >= 19.99 and bz.bottom() <= 40.01
      and max(spigoli_lontani(pz)) < 15.0, (bz, spigoli_lontani(pz)))
vuoto, iv = T.trace(np.zeros((50, 50), np.float32), 10.0, 10.0, "outline")
check("D7 immagine bianca: nessun tracciato e nessun errore", vuoto.isEmpty() and iv["curves"] == 0 and iv["nodes"] == 0)
grande = np.clip(cv2.resize(dark, None, fx=2.4, fy=2.4, interpolation=cv2.INTER_CUBIC), 0, 1)
t0 = time.time()
pg, ig = T.trace(grande, 240.0, 240.0, "outline")
dt = time.time() - t0
check("D8 immagine da 2400 punti su 240 mm: meno di 8 secondi", dt < 8.0 and ig["curves"] >= 12, (round(dt, 2), ig))
pc, ic = T.trace(dark, W_MM, W_MM, "centerline")
check("D9 la «linea centrale» c'è ancora e dà tracciati aperti", ic["curves"] > 10 and not pc.isEmpty())
from PIL import Image  # noqa: E402

pil = Image.fromarray(np.clip((1 - dark) * 255, 0, 255).astype(np.uint8), "L")
fv = photo.to_vectors(pil, W_MM, W_MM, tones=2)
check("D10 «foto → vettori» (che usa lo stesso contorno) dà ancora riempimenti e contorno",
      len(fv["fills"]) >= 1 and fv["outline"] is not None and not fv["outline"].isEmpty())

# ------------------------------------------------------------------ E: la finestra
from freelasercut.ui import main_window  # noqa: E402
from freelasercut.ui.dialogs_trace import TraceDialog  # noqa: E402

main_window.apply_look(app)
w = main_window.MainWindow()
w.resize(1300, 850)
w.show()
app.processEvents()


class _Img:
    w, h = W_MM, W_MM
    brightness = contrast = 0.0
    gamma = 1.0


dlg = TraceDialog(_Img(), pil, 1, w)
dlg.timer.stop()
dlg._run()
check("E1 finestra «Vettorizza immagine»: con le regolazioni di partenza dà il tracciato nuovo e scrive tracciati e "
      "nodi", dlg.result is not None and dlg.result == T.trace(dlg.dark, W_MM, W_MM, **dlg.params())[0]
      and "tracciati" in dlg.info.text() and "nodi" in dlg.info.text(), dlg.info.text())
check("E2 regolazioni di partenza invariate: dettaglio 60, morbidezza 50, spigoli 55, macchie 0,30 mm, contorno",
      (dlg.detail.value(), dlg.smooth.value(), dlg.corner.value(), dlg.speck.value(), dlg.mode.currentData())
      == (60, 50, 55, 30, "outline"))
m_fin = misura(dlg.result)
check("E3 il tracciato della finestra è fedele come quello misurato sopra", m_fin[0] <= 20 and m_fin[2] >= 0.90, m_fin)
dlg.detail.setValue(100)
dlg.timer.stop()
dlg._run()
check("E4 spostando «Dettaglio» l'anteprima si rifà con più nodi", dlg.result is not None
      and "nodi" in dlg.info.text() and dlg.result.elementCount() > pa.elementCount())
dlg.close()

# ------------------------------------------------------------------ X: guasti voluti
dark = IMG[(12.5, "sfumata")]
vera = T.contours_subpixel
T.contours_subpixel = lambda img_, t_: [x + 0.5 for x in vera(img_, t_)]  # guasto: bordo spostato di mezzo pixel
mx = misura(T.trace(dark, W_MM, W_MM, "outline")[0])
T.contours_subpixel = vera
check("X1 guasto: bordo spostato di mezzo pixel → C1 se ne accorge", mx[0] > 20 or mx[1] > 60, mx)


def sui_pixel(img_, t_):  # guasto: contorno sui pixel della maschera, come prima
    cs = cv2.findContours((img_ > t_).astype(np.uint8), cv2.RETR_LIST, cv2.CHAIN_APPROX_NONE)[0]
    return [c.reshape(-1, 2).astype(float) for c in cs if len(c) >= 3]


T.contours_subpixel = sui_pixel
mx = misura(T.trace(dark, W_MM, W_MM, "outline")[0])
T.contours_subpixel = vera
check("X2 guasto: contorno sui pixel invece che dentro il pixel → C1 se ne accorge", mx[0] > 20 or mx[1] > 60, mx)


def con_apri_chiudi(img_, t_):  # guasto: macchie tolte con apri/chiudi, come prima
    k = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3))
    m_ = cv2.morphologyEx(cv2.morphologyEx((img_ > t_).astype(np.uint8), cv2.MORPH_OPEN, k), cv2.MORPH_CLOSE, k)
    return vera(np.where(m_ > 0, np.maximum(img_, t_ + 0.01), np.minimum(img_, t_ - 0.01)), t_)


T.contours_subpixel = con_apri_chiudi
mx = misura(T.trace(dark, W_MM, W_MM, "outline")[0])
T.contours_subpixel = vera
check("X3 guasto: macchie tolte con apri/chiudi → C2 se ne accorge (tratti sottili persi)", mx[2] < 0.90, mx)
veri_spigoli = T._corners
T._corners = lambda q, k, deg, g=0: np.zeros(0, np.int64)  # guasto: nessuno spigolo riconosciuto
px_, _i = T.trace(dark, W_MM, W_MM, "outline")
T._corners = veri_spigoli
check("X4 guasto: spigoli non riconosciuti → C5 se ne accorge", max(spigoli_lontani(px_)) > 15.0, spigoli_lontani(px_))
vera_punta = T._sharp_corner
T._sharp_corner = lambda q, c, k, left, right, reach, straight=0.25: (q[c], False)  # guasto: punte non rifatte
px_, _i = T.trace(dark, W_MM, W_MM, "outline")
T._sharp_corner = vera_punta
check("X5 guasto: spigoli lasciati arrotondati → C5 se ne accorge", max(spigoli_lontani(px_)) > 15.0,
      spigoli_lontani(px_))
vero_fit = T._fit
T._fit = lambda P, t0, t1, tol2, out, w=2: vero_fit(P, t0, t1, tol2 * 400.0, out, w)  # guasto: tolleranza × 20
mx = misura(T.trace(dark, W_MM, W_MM, "outline")[0])
T._fit = vero_fit
check("X6 guasto: tolleranza delle curve ignorata → C1 se ne accorge", mx[0] > 20 or mx[1] > 60, mx)
era_parte = T.CORNER_SHARE
T.CORNER_SHARE = 0.0  # guasto: ogni curva stretta presa per uno spigolo
piccolo = disco(40, 20.2, 19.7, 3.0)
pt, it_ = T.trace(piccolo.astype(np.float32), 4.0, 4.0, "outline", min_size_mm=0.0)
T.CORNER_SHARE = era_parte
pb, ib = T.trace(piccolo.astype(np.float32), 4.0, 4.0, "outline", min_size_mm=0.0)
dritti = lambda p_: sum(1 for i in range(p_.elementCount()) if p_.elementAt(i).type == QPainterPath.LineToElement)  # noqa: E731
check("X7 un cerchietto di 3 pixel di raggio resta tondo (nessun tratto dritto); con il guasto «ogni curva stretta è "
      "uno spigolo» diventa a spigoli", dritti(pb) == 0 and ib["curves"] == 1 and (dritti(pt) > 0 or it_["nodes"] != ib["nodes"]),
      (dritti(pb), ib, dritti(pt), it_))
m_ok = misura(T.trace(dark, W_MM, W_MM, "outline")[0])
check("X8 tolti i guasti, tutto torna a posto", m_ok[0] <= 20 and m_ok[2] >= 0.90, m_ok)

ok = sum(results)
print(f"\n{ok}/{len(results)} superati")
from _uscita import esci  # noqa: E402

esci(0 if ok == len(results) else 1)
