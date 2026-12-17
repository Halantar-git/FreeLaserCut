# FreeLaserCut — © 2026 fringuello79 — GPL-3.0-or-later
"""Versione 0.23.18 (Daniel, 17/12, «Dima penne»): con la partenza dall'origine utente o dalla testa, spegnendo
«Incidi» sul livello della dima la scritta si spostava sull'origine.

Causa (sempre stata così): il punto scelto con i 9 pallini si prende sull'ingombro di quello che si incide; spenta la
dima l'ingombro è solo la scritta. Ora la spunta «Il punto vale per tutto il disegno, anche i livelli spenti»
(Laser → Posizionamento, spenta di serie): l'ingombro è tutto quello che si vede sul piano (fuori le forme e i livelli
nascosti e i livelli strumenti dal 30).

A  spunta spenta: righe identiche a prima, in tutti i modi.
B  spunta accesa, dima spenta: ogni riga di movimento è quella delle coordinate assolute spostata di (origine − punto
   scelto su tutto il disegno), per i 9 punti, dalla testa e dall'origine: la scritta non si muove rispetto alla dima.
C  spunta accesa con tutto acceso, o in coordinate assolute: righe identiche a spunta spenta.
D  fuori dal riferimento: forma nascosta, livello nascosto, livello strumenti (contorno del materiale lontano).
E  «Solo gli oggetti selezionati» con la spunta: la selezione resta dov'è rispetto al disegno intero.
F  finestra: spunta nel pannello Laser, grigia in assolute, ricordata, nel lavoro; cambiarla rifà il lavoro (riuso).
G  guasti voluti: riferimento ignorato, livelli strumenti contati, forme nascoste contate.
Uso: python tests/test_v2318_riferimento_tutto.py [banco]
"""
import os
import re
import sys
import tempfile
import time

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["APPDATA"] = tempfile.mkdtemp()
os.environ["XDG_CONFIG_HOME"] = tempfile.mkdtemp()
os.environ["FLC_SETTINGS_INI"] = os.path.join(tempfile.mkdtemp(), "prova.ini")
os.environ["FLC_UI"] = sys.argv[1] if len(sys.argv) > 1 else "classica"
os.environ["FLC_NO_DIALOGS"] = "1"
os.environ["FLC_NO_FIRST_RUN"] = "1"
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tests"))
from PySide6.QtGui import QTransform  # noqa: E402
from PySide6.QtWidgets import QApplication, QMessageBox  # noqa: E402

app = QApplication([])
QMessageBox.question = staticmethod(lambda *a, **k: QMessageBox.Yes)
QMessageBox.information = staticmethod(lambda *a, **k: QMessageBox.Ok)
QMessageBox.warning = staticmethod(lambda *a, **k: QMessageBox.Ok)

from freelasercut.core import gcode, geom  # noqa: E402
from freelasercut.core.document import Document, RectShape, TextShape  # noqa: E402
from freelasercut.profile import MachineProfile  # noqa: E402
from _uscita import esci  # noqa: E402

UI = os.environ["FLC_UI"]
results = []


def check(name, cond, info=""):
    results.append(bool(cond))
    print(("  OK  " if cond else "  KO  ") + f"[{UI}] " + name + (f"  [{info}]" if info and not cond else ""), flush=True)


def at(s, x, y):
    s.tf = QTransform.fromTranslate(x, y)
    return s


def dima():
    """Come il file di Daniel: dima (rettangolo da tagliare, livello 12), scritta incisa (livello 1), contorno del
    materiale sul livello strumenti 30. Un nome inventato, non quello del file."""
    d = Document()
    d.layer(1).mode = "line"  # contorno della scritta: le righe sono esattamente spostate (il riempimento segue la
    # griglia delle righe del piano e cambierebbe di qualche centesimo)
    d.layer(12).mode = "line"
    d.shapes = [at(RectShape(140.0, 37.0, layer=12), 10.0, 10.0),
                at(TextShape("Prova", family="Arial", size=8.0, layer=1), 60.0, 20.0),
                at(RectShape(15.0, 40.0, layer=30), 95.0, 11.0)]
    d.layer(30)
    return d


prof = MachineProfile(name="p", model="p", bed_x=400.0, bed_y=400.0, origin_corner="fl", negative_space=False)
ORIG, HEAD = (50.0, 60.0), (120.0, 90.0)


def job(doc, mode="origin", anchor=0, tutto=False, only=None):
    """Senza l'ottimizzazione dei percorsi: l'ordine dei tratti dipende dal punto di partenza, e qui si confronta solo
    dove finisce il disegno."""
    return gcode.generate(doc, prof, gcode.JobOptions(start_from=mode, anchor=anchor, anchor_all=tutto, only_ids=only,
                                                       work_origin=ORIG, current_pos=HEAD, optimize=False,
                                                       inner_first=False))


NUM = re.compile(r"([XY])(-?\d+(?:\.\d+)?)")


def moves(j):
    """Le righe di movimento con le loro coordinate, nell'ordine: [(comando, {X:…, Y:…})]."""
    out = []
    righe = j.lines
    fine = max(i for i, ln in enumerate(righe) if ln.startswith("M5"))  # il ritorno a fine lavoro non c'entra
    for ln in righe[:fine]:
        if ln.startswith(("G0 ", "G1 ", "X", "Y")) and NUM.search(ln):
            cmd = ln.split()[0] if ln.startswith("G") else "G1"
            out.append((cmd, {k: float(v) for k, v in NUM.findall(ln)}))
    return out


def spostate(a, b, dx, dy, tol=0.0015):
    """Ogni movimento di b è quello di a spostato di (dx, dy)."""
    ma, mb = moves(a), moves(b)
    if len(ma) != len(mb) or not ma:
        return False, f"righe {len(ma)} contro {len(mb)}"
    for (ca, pa), (cb, pb) in zip(ma, mb):
        if ca != cb or set(pa) != set(pb):
            return False, (ca, pa, cb, pb)
        for k, d in (("X", dx), ("Y", dy)):
            if k in pa and abs(pb[k] - (pa[k] + d)) > tol:
                return False, (k, pa, pb, d)
    return True, ""


# ====================================================================== A
print("--- A. spunta spenta: come prima")
d = dima()
for mode in ("absolute", "current", "origin"):
    for out12 in (True, False):
        d.layer(12).output = out12
        a = job(d, mode, 4)
        b = gcode.generate(d, prof, gcode.JobOptions(start_from=mode, anchor=4, work_origin=ORIG, current_pos=HEAD,
                                                     optimize=False, inner_first=False))
        check(f"A {mode}, dima {'accesa' if out12 else 'spenta'}: righe identiche al lavoro senza il campo nuovo",
              a.lines == b.lines)
d.layer(12).output = False
r_scritta = d.bounds([d.shapes[1]])
for k in (0, 4, 8):
    ok, info = spostate(job(d, "absolute"), job(d, "origin", k), -geom.rect_anchor(r_scritta, k).x(),
                        -geom.rect_anchor(r_scritta, k).y())
    check(f"A punto {k}, dima spenta, spunta spenta: la scritta si aggancia a sé stessa (il comportamento di prima)",
          ok, info)

# ====================================================================== B
print("--- B. spunta accesa, dima spenta: la scritta resta al suo posto rispetto alla dima")
tutto = gcode.riferimento_tutto(d)
r_dima = d.bounds([d.shapes[0]])
check("B0 il riferimento è la dima + la scritta (il contorno del materiale sul livello 30 no)",
      abs(tutto.left() - r_dima.left()) < 1e-6 and abs(tutto.bottom() - r_dima.bottom()) < 1e-6
      and abs(tutto.width() - r_dima.width()) < 1e-6, (tutto, r_dima))
male = []
for mode, target in (("origin", ORIG), ("current", HEAD)):
    for k in range(9):
        p = geom.rect_anchor(tutto, k)
        ok, info = spostate(job(d, "absolute"), job(d, mode, k, True), -p.x(), -p.y())
        if not ok:
            male.append((mode, k, info))
check("B1 dalla testa e dall'origine, 9 punti: ogni movimento = coordinate assolute − punto scelto su tutto il disegno",
      not male, male[:2])
j_on = job(d, "origin", 0, True)
d.layer(12).output = True
j_tutto_acceso = job(d, "origin", 0, False)
d.layer(12).output = False
sc_on = [m for m in moves(j_on)]
check("B2 i numeri della scritta con la dima spenta sono gli stessi che con la dima accesa (le sue righe ci sono tutte)",
      all(m in moves(j_tutto_acceso) for m in sc_on), len(sc_on))

# ====================================================================== C
print("--- C. quando la spunta non cambia niente")
d.layer(12).output = True
for mode in ("current", "origin"):
    for k in (0, 4, 8):
        check(f"C1 {mode}, punto {k}, tutto acceso: righe identiche con e senza spunta",
              job(d, mode, k, True).lines == job(d, mode, k, False).lines)
d.layer(12).output = False
check("C2 coordinate assolute: righe identiche con e senza spunta",
      job(d, "absolute", 4, True).lines == job(d, "absolute", 4, False).lines)

# ====================================================================== D
print("--- D. fuori dal riferimento")
d2 = dima()
d2.layer(12).output = False
base = job(d2, "origin", 0, True).lines
lontano = at(RectShape(30.0, 30.0, layer=31), 300.0, 300.0)
d2.shapes.append(lontano)
check("D1 una forma lontana su un livello strumenti (31) non sposta niente", job(d2, "origin", 0, True).lines == base)
d2.shapes[-1] = at(RectShape(30.0, 30.0, layer=5), 300.0, 300.0)
d2.layer(5).output = False
d2.shapes[-1].hidden = True
check("D2 una forma nascosta lontana non sposta niente", job(d2, "origin", 0, True).lines == base)
d2.shapes[-1].hidden = False
d2.layer(5).show = False
check("D3 una forma lontana su un livello nascosto non sposta niente", job(d2, "origin", 0, True).lines == base)
d2.layer(5).show = True
d0 = dima()
d0.layer(12).output = False
check("D4 la stessa forma visibile con «Incidi» spento conta: il punto in basso a sinistra non cambia, quello in alto "
      "a destra sì", job(d2, "origin", 0, True).lines == base
      and job(d2, "origin", 8, True).lines != job(d0, "origin", 8, True).lines)

# ====================================================================== E
print("--- E. solo la selezione")
d.layer(12).output = True
sel = {d.shapes[1].id}
p = geom.rect_anchor(gcode.riferimento_tutto(d), 0)
ok, info = spostate(job(d, "absolute", only=sel), job(d, "origin", 0, True, only=sel), -p.x(), -p.y())
check("E1 «Solo gli oggetti selezionati» con la spunta: la scritta resta dov'è rispetto alla dima", ok, info)
q = geom.rect_anchor(d.bounds([d.shapes[1]]), 0)
ok, info = spostate(job(d, "absolute", only=sel), job(d, "origin", 0, False, only=sel), -q.x(), -q.y())
check("E2 senza spunta come prima: la selezione si aggancia a sé stessa", ok, info)

# ====================================================================== F finestra
print("--- F. finestra")
from freelasercut.ui.main_window import MainWindow  # noqa: E402

w = MainWindow()
w.resize(1500, 950)
w.show()
for _ in range(30):
    app.processEvents()
    time.sleep(0.01)
w.set_active_profile(prof)
lp = w.laser
check("F1 la spunta c'è nel pannello Laser, spenta di serie", hasattr(lp, "anchor_all") and not lp.anchor_all.isChecked())
lp.start_from.setCurrentIndex(lp.start_from.findData("absolute"))
check("F2 grigia in coordinate assolute", not lp.anchor_all.isEnabled())
lp.start_from.setCurrentIndex(lp.start_from.findData("origin"))
check("F3 attiva con l'origine utente", lp.anchor_all.isEnabled())
lp.anchor_all.setChecked(True)
check("F4 ricordata nelle impostazioni", w.qs.value("anchor_all") == "true")
check("F5 arriva nelle opzioni del lavoro", w.job_options().anchor_all is True)
w.editor.doc.shapes = []
dd = dima()
dd.layer(12).output = False
w.editor.add([s for s in dd.shapes])
for i in (1, 12, 30):
    w.editor.doc.layer(i).mode = dd.layer(i).mode
w.editor.doc.layer(12).output = False
w.work_origin_on_bed = lambda: ORIG
l_tutto = list(w.build_job().lines)
lp.anchor_all.setChecked(False)
l_solo = list(w.build_job().lines)
check("F6 cambiando la spunta il lavoro si rifà (niente lavoro vecchio riusato)", l_tutto != l_solo)
lp.anchor_all.setChecked(True)
check("F7 e tornando indietro torna uguale", list(w.build_job().lines) == l_tutto)
tip = lp.anchor_all.toolTip()
check("F8 il suggerimento spiega a che cosa serve", "dima" in tip and "9 pallini" in tip, tip[:80])

# ====================================================================== G guasti voluti
print("--- G. guasti voluti")
orig_rt, orig_tool = gcode.riferimento_tutto, gcode.TOOL_LAYER
d.layer(12).output = False
gcode.riferimento_tutto = lambda doc: None
p = geom.rect_anchor(tutto, 0)
check("G1 riferimento ignorato: la prova B se ne accorge",
      not spostate(job(d, "absolute"), job(d, "origin", 0, True), -p.x(), -p.y())[0])
gcode.riferimento_tutto = orig_rt
gcode.TOOL_LAYER = 99
d3 = dima()
d3.layer(12).output = False
d3.shapes.append(at(RectShape(30.0, 30.0, layer=31), 300.0, 300.0))
base3 = job(d3, "origin", 8, True).lines
gcode.TOOL_LAYER = orig_tool
check("G2 livelli strumenti contati: la prova D1 se ne accorge", base3 != job(d3, "origin", 8, True).lines)


def con_nascoste(doc):
    rects = [s.bounds() for s in doc.shapes if s.layer < gcode.TOOL_LAYER]
    return geom.rect_union(rects) if rects else None


d4 = dima()
d4.layer(12).output = False
nascosta = at(RectShape(30.0, 30.0, layer=5), 300.0, 300.0)
nascosta.hidden = True
d4.shapes.append(nascosta)
giusto = job(d4, "origin", 8, True).lines
gcode.riferimento_tutto = con_nascoste
check("G3 forme nascoste contate: la prova D2 se ne accorge", job(d4, "origin", 8, True).lines != giusto)
gcode.riferimento_tutto = orig_rt

w.close()
ok = sum(results)
print(f"\n{ok}/{len(results)} superati")
esci(0 if ok == len(results) else 1)
