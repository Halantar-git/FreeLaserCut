# FreeLaserCut — © 2026 fringuello79 — GPL-3.0-or-later
"""Versione 0.23.17, due richieste del 12/12/2026.

1. JP (issue su GitHub): affettare un'ala 3D in centine di balsa una ogni 50 o 100 mm. In «Scultura 3D», a strati, la
   distanza fra le fette era sempre lo spessore (massimo 20 mm). Ora c'è «Una fetta ogni … mm»: uguale allo spessore =
   come prima (fette da incollare), più grande = fette staccate, centrate sul loro taglio, senza segni della fetta sopra.
2. Luca (Telegram): K40 M2 Nano, le linee veloci non partono e la testa resta ferma con il laser acceso. Avviso prima
   dell'avvio per le linee (e i contorni ripassati) oltre i 50 mm/s sulla K40. Solo un avviso: il G-code non cambia.

A. scultura (calcolo): spaziatura assente/uguale/più piccola = identico a prima; 50 e 100 mm su un'ala lunga 300 mm;
   fette centrate e staccate di spaziatura − spessore; niente segni; spaziatura più lunga del modello; valori sbagliati;
   resa 3D; incastro non toccato.
B. finestra: la casella c'è solo a strati, segue lo spessore finché non la cambi, non scende sotto lo spessore; il calcolo
   la usa; values() la passa.
C. K40: soglia, livelli Linea, riempimento con e senza contorno ripassato, macchina GRBL, G-code identico, l'avviso va fra
   gli avvisi (non blocca) nel controllo prima dell'avvio.
X. guasti messi apposta.
Uso: python tests/test_v2317_centine_k40.py [classica|banco]
"""
import math
import os
import sys
import tempfile

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
UI = "banco" if "banco" in sys.argv else "classica"
os.environ["FLC_UI"] = UI
os.environ["FLC_LANG"] = "it"
for _k in ("FLC_NO_DIALOGS", "FLC_NO_FIRST_RUN", "FLC_NO_UPDATE"):
    os.environ[_k] = "1"
_T = tempfile.mkdtemp()
os.environ["APPDATA"] = _T
os.environ["XDG_CONFIG_HOME"] = _T
os.environ["FLC_SETTINGS_INI"] = os.path.join(_T, "prova.ini")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import numpy as np  # noqa: E402
from PySide6.QtGui import QTransform  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

app = QApplication.instance() or QApplication([])
from freelasercut.core import gcode, render3d as R, sculpt as S  # noqa: E402
from freelasercut.core.document import Document, RectShape  # noqa: E402
from freelasercut.profile import MachineProfile  # noqa: E402
from freelasercut.ui import dialogs_sculpt as DS  # noqa: E402

results = []


def check(name, cond, info=""):
    results.append(bool(cond))
    print(("  OK  " if cond else "  KO  ") + f"[{UI}] " + name, info if not cond else "", flush=True)


# ------------------------------------------------------------------ un'ala: profilo alare estruso lungo z per 300 mm
def profilo(corda=120.0, n=60, spess=0.12):
    """Profilo simmetrico (forma NACA 00xx), corda in mm -> anello (x, y) chiuso, senso antiorario."""
    xs = (1 - np.cos(np.linspace(0, np.pi, n))) / 2
    yt = 5 * spess * (0.2969 * np.sqrt(xs) - 0.1260 * xs - 0.3516 * xs ** 2 + 0.2843 * xs ** 3 - 0.1036 * xs ** 4)
    up = np.c_[xs * corda, yt * corda]
    lo = np.c_[xs[::-1] * corda, -yt[::-1] * corda]
    ring = np.r_[lo[:-1], up[:-1]]
    return ring


def estruso(ring, z0, z1):
    """Prisma chiuso: anello a z0 e a z1, fianchi e due tappi a ventaglio dal centro."""
    m = len(ring)
    c = ring.mean(0)
    V = np.r_[np.c_[ring, np.full(m, z0)], np.c_[ring, np.full(m, z1)], [[c[0], c[1], z0], [c[0], c[1], z1]]]
    F = []
    for i in range(m):
        j = (i + 1) % m
        F += [[i, j, m + j], [i, m + j, m + i]]
        F += [[2 * m, j, i], [2 * m + 1, m + i, m + j]]
    return S._clean(V, np.array(F))


RING = profilo()
AREA = 0.5 * abs(np.dot(RING[:, 0], np.roll(RING[:, 1], 1)) - np.dot(RING[:, 1], np.roll(RING[:, 0], 1)))
ALA = estruso(RING, 0.0, 300.0)


def firma(sc):
    """Tutto quello che esce dal calcolo, per confrontare due sculture."""
    out = []
    for p in sorted(sc.pieces, key=lambda p: p.order):
        out.append((p.name, p.kind, round(p.plane, 9), [np.round(np.asarray(r), 9).tolist() for r in p.island.rings],
                    [np.round(np.asarray(g), 9).tolist() for g in p.guides], p.order,
                    None if p.label is None else tuple(round(v, 9) for v in p.label)))
    return (sc.style, sc.thickness, out)


# ================================================================== A. calcolo
cuore = S.prepared(S.builtin("heart"), "z", 120.0)
base = firma(S.layered(cuore, 3.0))
check("A1 senza «una fetta ogni», con la stessa misura dello spessore o con una più piccola: scultura identica a prima "
      "(cuore 120 mm, 3 mm)", all(firma(S.layered(cuore, 3.0, spacing=g)) == base for g in (None, 3.0, 2.0, 0.5)))
L0 = S.layered(cuore, 3.0)
check("A2 …e fette da incollare: c'è il contorno della fetta sopra (segni), spaziatura registrata 0, non «staccate»",
      sum(len(p.guides) > 0 for p in L0.pieces) > 10 and L0.spacing == 0.0 and not L0.apart(), L0.spacing)


def a3(gap=50.0, t=3.0):
    sc = S.layered(ALA, t, spacing=gap)
    ps = sorted(sc.pieces, key=lambda p: p.order)
    n = int(round(300.0 / gap))
    centri = [p.plane + t / 2 for p in ps]
    attesi = [(i + 0.5) * 300.0 / n for i in range(n)]
    aree = [p.island.area() for p in ps]
    return (len(ps) == n and sc.apart() and sc.spacing == gap
            and max(abs(a - b) for a, b in zip(centri, attesi)) < 1e-9
            and all(not p.guides for p in ps) and max(abs(a / AREA - 1) for a in aree) < 0.01
            and [p.name for p in ps] == [str(i + 1) for i in range(n)]), (len(ps), centri, attesi, aree[:2], AREA)


ok, info = a3()
check("A3 ala lunga 300 mm, balsa 3 mm, una fetta ogni 50 mm: 6 centine a 25, 75 … 275 mm, ognuna con il profilo intero "
      "(area entro l'1 %), numerate 1–6, senza segni", ok, info)
ok, info = a3(100.0, 2.0)
check("A4 una ogni 100 mm con balsa 2 mm: 3 centine a 50, 150, 250 mm", ok, info)

sc = S.layered(ALA, 3.0, spacing=50.0)
ps = sorted(sc.pieces, key=lambda p: p.order)
spazi = [ps[i + 1].plane - (ps[i].plane + 3.0) for i in range(len(ps) - 1)]
check("A5 le centine sono staccate: fra una e l'altra 47 mm di vuoto (spaziatura − spessore)",
      max(abs(s - 47.0) for s in spazi) < 1e-9, spazi)
parti = R.sculpture_parts(sc)
zz = [(float(tri[..., 2].min()), float(tri[..., 2].max())) for tri, _ in parti]
check("A6 nella resa 3D ogni centina va da (centro − 1,5) a (centro + 1,5) mm",
      all(abs(a - (p.plane)) < 1e-6 and abs(b - (p.plane + 3.0)) < 1e-6 for (a, b), p in zip(zz, ps)), zz[:3])
uno = S.layered(ALA, 3.0, spacing=500.0)
check("A7 spaziatura più lunga dell'ala: una centina sola, a metà", len(uno.pieces) == 1
      and abs(uno.pieces[0].plane + 1.5 - 150.0) < 1e-9, [p.plane for p in uno.pieces])
errori = []
for g in (float("nan"), float("inf")):
    try:
        S.layered(ALA, 3.0, spacing=g)
        errori.append(("nessun errore", g))
    except ValueError as ex:
        if "distanza" not in str(ex):
            errori.append((str(ex), g))
check("A8 spaziatura non valida (NaN, infinito): errore chiaro, niente calcolo", not errori, errori)
try:
    S.layered(estruso(RING, 0.0, 3000.0), 0.5, spacing=1.0)
    troppe = False
except ValueError as ex:
    troppe = "al massimo" in str(ex)
check("A9 il limite dei pezzi vale anche con le fette staccate", troppe)
inc = S.interlocking(cuore, 3.0, 4, 4)
check("A10 «a incastro» non cambia: spaziatura 0, non «staccate»", inc.spacing == 0.0 and not inc.apart())

# ================================================================== B. finestra
d = DS.SculptDialog(None, (400.0, 400.0))
d._timer.stop()
d.style.setCurrentIndex(d.style.findData("layers"))
app.processEvents()
vis_strati = d.gap.isVisibleTo(d) and d.gap_name.isVisibleTo(d)
d.style.setCurrentIndex(d.style.findData("interlocking"))
app.processEvents()
vis_inc = d.gap.isVisibleTo(d)
d.style.setCurrentIndex(d.style.findData("layers"))
app.processEvents()
check("B1 «Una fetta ogni» c'è solo a strati", vis_strati and not vis_inc, (vis_strati, vis_inc))


def b2():
    d.thick.setValue(3.0)
    d.gap.setValue(3.0)
    passi = []
    d.thick.setValue(2.85)
    passi.append(("segue lo spessore", d.gap.value() == 2.85 and d.spacing() == 2.85))
    d.gap.setValue(1.0)
    passi.append(("non scende sotto lo spessore", d.gap.value() == 2.85))
    d.gap.setValue(50.0)
    d.thick.setValue(2.0)
    passi.append(("cambiata a mano: resta 50", d.gap.value() == 50.0))
    d.thick.setValue(3.0)
    passi.append(("resta 50 anche con lo spessore più grande", d.gap.value() == 50.0))
    d.gap.setValue(3.0)
    d.thick.setValue(2.5)
    passi.append(("tornata uguale: segue di nuovo", d.gap.value() == 2.5))
    return all(p[1] for p in passi), passi


ok, info = b2()
check("B2 la distanza segue lo spessore finché non la cambi, non scende mai sotto (anche con spessore 2,85)", ok, info)


def b3():
    d.model.setCurrentIndex(0)
    d.thick.setValue(3.0)
    d.gap.setValue(30.0)
    d._rebuild()
    s = d.sculpture
    v = d.values()
    return (s is not None and s.apart() and s.spacing == 30.0 and v["spacing"] == 30.0
            and all(not p.guides for p in s.pieces)), (s and s.spacing, v, d.error)


ok, info = b3()
check("B3 calcolo dalla finestra con una fetta ogni 30 mm: fette staccate, values() la passa", ok, info)
d.gap.setValue(3.0)
d._rebuild()
check("B4 rimessa uguale allo spessore: di nuovo fette da incollare", d.sculpture is not None and not d.sculpture.apart()
      and any(p.guides for p in d.sculpture.pieces), d.error)


# ================================================================== C. K40
def lavoro(prof, mode="line", speed=6000.0, outline=False, o_speed=1200.0, warn=None):
    doc = Document()
    r = RectShape(40, 20)
    r.apply(QTransform.fromTranslate(100, 100))
    doc.add(r)
    cs = doc.layer(1)
    cs.mode, cs.speed, cs.power_max = mode, speed, 50
    if outline:
        cs.outline, cs.outline_speed, cs.outline_power, cs.outline_passes = True, o_speed, 50, 1
    vero = gcode.K40_LINE_WARN
    if warn is not None:
        gcode.K40_LINE_WARN = warn
    try:
        return gcode.generate(doc, prof, gcode.JobOptions(start_from="absolute")), cs.label()
    finally:
        gcode.K40_LINE_WARN = vero


def avvisi_k40(job):
    return [w for w in job.warnings if "Sulla K40 sopra i 50 mm/s" in w]


K40 = MachineProfile.k40("M2")
GRBL = MachineProfile()


def c1():
    passi = []
    for v, atteso in ((6000.0, 1), (3001.0, 1), (3000.0, 0), (1200.0, 0)):
        job, nome = lavoro(K40, speed=v)
        a = avvisi_k40(job)
        passi.append((v, len(a) == atteso and all(w.startswith(nome + ":") and f"{v:g} mm/min" in w for w in a), a))
    return all(p[1] for p in passi), passi


ok, info = c1()
check("C1 K40, livello Linea: avviso sopra 3000 mm/min (50 mm/s), con nome del livello e velocità; a 3000 e sotto no",
      ok, info)
job, _ = lavoro(K40, mode="fill", speed=15000.0)
check("C2 K40, riempimento veloce (250 mm/s) senza contorno: nessun avviso (lì la scheda fa la rampa)",
      not avvisi_k40(job), avvisi_k40(job))
job, _ = lavoro(K40, mode="fill", speed=15000.0, outline=True, o_speed=6000.0)
job2, _ = lavoro(K40, mode="fill", speed=15000.0, outline=True, o_speed=1200.0)
check("C3 K40, riempimento con contorno ripassato a 100 mm/s: avviso; a 20 mm/s no",
      len(avvisi_k40(job)) == 1 and "6000 mm/min" in avvisi_k40(job)[0] and not avvisi_k40(job2),
      (avvisi_k40(job), avvisi_k40(job2)))
job, _ = lavoro(GRBL, speed=12000.0)
check("C4 macchina GRBL con linee a 200 mm/s: nessun avviso K40", not avvisi_k40(job), avvisi_k40(job))
a, _ = lavoro(K40, speed=6000.0)
b, _ = lavoro(K40, speed=6000.0, warn=1e12)
check("C5 è solo un avviso: il G-code è identico con e senza", a.lines == b.lines and len(a.lines) > 5
      and avvisi_k40(a) and not avvisi_k40(b))

from freelasercut.ui.main_window import MainWindow  # noqa: E402

w = MainWindow()
w.resize(1300, 850)
job, nome = lavoro(K40, speed=6000.0)
block, warn = w.preflight(job)
check("C6 nel controllo prima dell'avvio l'avviso è fra gli avvisi, non fra i blocchi",
      any("Sulla K40 sopra i 50 mm/s" in x for x in warn) and not any("Sulla K40" in x for x in block), (block, warn))


# ================================================================== X. guasti messi apposta
def guasto(nome, metti, togli, prova):
    metti()
    try:
        ok_, info_ = prova()
    finally:
        togli()
    check(f"{nome} → la prova se ne accorge", not ok_, info_)
    ok2, info2 = prova()
    check(f"{nome}: tolto il guasto la prova torna verde", ok2, info2)


_lay = S.layered
guasto("X1 guasto: la spaziatura viene ignorata", lambda: setattr(S, "layered", lambda m, t=3.0, min_area=None, tick=None,
                                                                  spacing=None: _lay(m, t, min_area, tick)),
       lambda: setattr(S, "layered", _lay), a3)
_w = gcode.K40_LINE_WARN
guasto("X2 guasto: soglia K40 sbagliata (avviso solo sopra 100 mm/s)", lambda: setattr(gcode, "K40_LINE_WARN", 6000.0),
       lambda: setattr(gcode, "K40_LINE_WARN", _w), c1)
_sp = DS.SculptDialog.spacing
guasto("X3 guasto: la finestra non passa la distanza al calcolo", lambda: setattr(DS.SculptDialog, "spacing",
                                                                                lambda self: self.thick.value()),
       lambda: setattr(DS.SculptDialog, "spacing", _sp), b3)
d.thick.valueChanged.disconnect(d._thick_changed)
guasto("X4 guasto: la distanza non segue lo spessore", lambda: None,
       lambda: d.thick.valueChanged.connect(d._thick_changed), b2)

d.reject()
print(f"{sum(results)}/{len(results)} superati", flush=True)
from _uscita import esci  # noqa: E402

esci(0 if all(results) else 1)
