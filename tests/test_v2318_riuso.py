# FreeLaserCut — © 2026 fringuello79 — GPL-3.0-or-later
"""Versione 0.23.18: riuso del lavoro già preparato (core/riuso.py, proposta approvata da Ale il 16/12/2026).

Il dato: il lavoro (righe di G-code, ingombri, avvisi, tempi, anteprima) è una funzione di disegno, livelli, foto,
piano attivo, profilo della macchina, opzioni del lavoro (partenza, testa, origine, fine lavoro, selezione, rotativo),
testo variabile, curve dei materiali imparati, lingua, versione e, per i testi, caratteri installati. Se tutto questo
è identico all'ultima preparazione il lavoro si riusa; al minimo cambiamento si prepara da capo.
Invarianti: mai un lavoro vecchio (si confrontano i dati, non ci si fida degli avvisi di modifica: qui i dati si
cambiano apposta SENZA avvisare nessuno); il lavoro riusato è identico riga per riga a uno preparato in quel momento;
il lavoro tenuto da parte non si può sporcare; {DATA}/{ORA}/{ANNO} = mai riuso; qualunque dubbio = niente riuso.

A. Impronta: ogni campo di livello, profilo e opzioni (presi in automatico), forme, foto, variabili, orologio, lingua,
   curve, piani, tipi sconosciuti, calcoli ricordati, tipi che si somigliano.
B. Memoria: copie indipendenti, chiave diversa, impronta troppo lenta, memoria finita.
C. Finestra vera: Contorno × 3, Anteprima → Contorno → Avvio sul simulatore (una sola preparazione); matrice dei
   cambiamenti fatti di nascosto (ogni volta lavoro nuovo e uguale a quello preparato da zero, poi di nuovo riuso);
   annullamento, memoria finita, dato che cambia mentre si prepara; avvisi e anteprima rimessi; interruttore; tempi.
D. A caso (seme fisso): sequenze di modifiche, a ogni passo il lavoro avuto contro quello preparato da zero.
X. Guasti messi apposta.
Uso: python tests/test_v2318_riuso.py [classica|banco]
"""
import contextlib
import copy
import dataclasses
import io
import os
import random
import sys
import tempfile
import time

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
UI = "banco" if ("banco" in sys.argv or os.environ.get("FLC_UI") == "banco") else "classica"
os.environ["FLC_UI"] = UI
for _k in ("FLC_NO_DIALOGS", "FLC_NO_FIRST_RUN", "FLC_NO_UPDATE"):
    os.environ[_k] = "1"
os.environ["FLC_PROVA_RIUSO"] = "1"  # ogni riuso di questa suite è confrontato con un lavoro preparato da zero
_T = tempfile.mkdtemp()
os.environ["APPDATA"] = _T
os.environ["XDG_CONFIG_HOME"] = _T
os.environ["FLC_SETTINGS_INI"] = os.path.join(_T, "prova.ini")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tests"))

from PIL import Image  # noqa: E402
from PySide6.QtGui import QPainterPath, QTransform  # noqa: E402
from PySide6.QtWidgets import QApplication, QMessageBox, QWidget  # noqa: E402

app = QApplication.instance() or QApplication([])
QMessageBox.question = staticmethod(lambda *a, **k: QMessageBox.Yes)
QMessageBox.information = staticmethod(lambda *a, **k: QMessageBox.Ok)
QMessageBox.warning = staticmethod(lambda *a, **k: QMessageBox.Ok)
QMessageBox.exec = lambda self: (setattr(self, "_auto", self.buttons()[0] if self.buttons() else None), 0)[1]
QMessageBox.clickedButton = lambda self: getattr(self, "_auto", None)
from freelasercut import i18n  # noqa: E402

i18n.set_language("it")
from freelasercut.core import burn_curve, gcode, riuso, variables  # noqa: E402
from freelasercut.core.document import (Document, EllipseShape, GroupShape, ImageShape, PathShape, Plate,  # noqa: E402
                                        RectShape, TextShape)
from freelasercut.grbl import SIM_PORT  # noqa: E402
from freelasercut.profile import MachineProfile  # noqa: E402
from freelasercut.ui import busy, main_window as mw  # noqa: E402
from _uscita import esci  # noqa: E402

results = []


def check(name, cond, info=""):
    results.append(bool(cond))
    print(("  OK  " if cond else "  KO  ") + f"[{UI}] " + name, info if not cond else "", flush=True)


def spin(t=0.05):
    end = time.time() + t
    while time.time() < end:
        app.processEvents()
        time.sleep(0.004)


def until(cond, timeout=10.0):
    end = time.time() + timeout
    while time.time() < end:
        app.processEvents()
        if cond():
            return True
        time.sleep(0.005)
    return bool(cond())


def altro(v):
    """Un valore diverso da v, dello stesso genere."""
    if isinstance(v, bool):
        return not v
    if isinstance(v, int):
        return v + 1
    if isinstance(v, float):
        return v + 0.5 if v == v else 1.0
    if isinstance(v, str):
        return v + "x"
    if v is None:
        return 1
    if isinstance(v, tuple):
        return v + (1,)
    if isinstance(v, list):
        return v + [1]
    if isinstance(v, dict):
        return {**v, "zz": 1}
    if isinstance(v, (set, frozenset)):
        return set(v) | {"zz"}
    raise TypeError(type(v).__name__)


def spostata(dx, dy):
    return QTransform.fromTranslate(dx, dy)


def disegno():
    d = Document()
    a = RectShape(30, 20)
    a.set_transform(spostata(20, 20))
    b = EllipseShape(15, 15)
    b.set_transform(spostata(80, 40))
    b.layer = 2
    p = QPainterPath()
    p.moveTo(0, 0)
    p.lineTo(25, 0)
    p.cubicTo(30, 5, 30, 15, 25, 20)
    c = PathShape(p)
    c.set_transform(spostata(120, 60))
    for s in (a, b, c):
        d.plates[0].shapes.append(s)
    d.used_layers()
    return d


# ============================================================================ A. impronta
print("A. Impronta")
doc, prof, opts = disegno(), MachineProfile(), gcode.JobOptions()
f0 = riuso.impronta(doc, prof, opts)
check("A1 stessi dati → stessa impronta, anche dopo aver preparato il lavoro e disegnato le forme",
      riuso.impronta(doc, prof, opts) == f0 and gcode.generate(doc, prof, opts) is not None
      and all(s.path() is not None for s in doc.shapes) and riuso.impronta(doc, prof, opts) == f0)
doc_b = disegno()
for sa, sb in zip(doc.shapes, doc_b.shapes):
    sb.id = sa.id
doc_b.plates[0].uid = doc.plates[0].uid
check("A1b due disegni uguali costruiti a parte (stessi identificativi) → stessa impronta; con un identificativo "
      "diverso no", riuso.impronta(doc_b, MachineProfile(), gcode.JobOptions()) == f0
      and riuso.impronta(disegno(), prof, opts) != f0)


def campo_per_campo(obj, nomi):
    """Ogni campo cambiato da solo deve cambiare l'impronta, e rimesso com'era deve ridare quella di prima."""
    muti, non_tornano = [], []
    for n in nomi:
        prima = getattr(obj, n)
        setattr(obj, n, altro(prima))
        if riuso.impronta(doc, prof, opts) == f0:
            muti.append(n)
        setattr(obj, n, prima)
        if riuso.impronta(doc, prof, opts) != f0:
            non_tornano.append(n)
    return muti, non_tornano


cs1 = doc.layers[1]
nomi_cs = [f.name for f in dataclasses.fields(cs1)]
m, t = campo_per_campo(cs1, nomi_cs)
check(f"A2 ogni campo del livello ({len(nomi_cs)}, presi dall'elenco dei campi) cambia l'impronta", not m and not t
      and len(nomi_cs) >= 45, (m, t))
nomi_p = sorted(vars(prof))
m, t = campo_per_campo(prof, nomi_p)
check(f"A3 ogni campo del profilo della macchina ({len(nomi_p)}) cambia l'impronta", not m and not t
      and len(nomi_p) >= 40, (m, t))
nomi_o = [f.name for f in dataclasses.fields(opts)]
m, t = campo_per_campo(opts, nomi_o)
SOLO_IN_UN_MODO = {"current_pos", "work_origin", "g54_offset"}
check(f"A4 ogni campo delle opzioni del lavoro ({len(nomi_o)}) cambia l'impronta; posizione della testa, origine "
      "utente e spostamento G54 solo nel modo di partenza che li usa", set(m) == SOLO_IN_UN_MODO and not t
      and len(nomi_o) >= 17, (m, t))


def conta_campo(campo, modo, no_g55=False):
    """(l'impronta cambia?, le righe del lavoro cambiano?) cambiando quel campo in quel modo di partenza."""
    o1 = dataclasses.replace(opts, start_from=modo, no_g55=no_g55, **{campo: (12.0, 7.0)})
    o2 = dataclasses.replace(o1, **{campo: (40.5, 33.0)})
    return (riuso.impronta(doc, prof, o1) != riuso.impronta(doc, prof, o2),
            bool(riuso.differenze(gcode.generate(doc, prof, o1), gcode.generate(doc, prof, o2))))


tabella = {(c, modo, g): conta_campo(c, modo, g) for c in sorted(SOLO_IN_UN_MODO)
           for modo in ("absolute", "current", "origin") for g in (False, True)}
attesi = {k: ((k[0] == "current_pos" and k[1] == "current") or (k[0] == "work_origin" and k[1] == "origin")
              or (k[0] == "g54_offset" and k[1] == "absolute" and k[2])) for k in tabella}
check("A16 testa, origine utente e G54: l'impronta li guarda esattamente nei modi in cui cambia il lavoro (righe, "
      "ingombri, avvisi, anteprima: 18 combinazioni confrontate)", all(tabella[k] == (attesi[k], attesi[k]) for k in tabella),
      [(k, tabella[k]) for k in tabella if tabella[k] != (attesi[k], attesi[k])])
prof.campo_di_domani = 3
f_d = riuso.impronta(doc, prof, opts)
prof.campo_di_domani = 4
check("A5 un campo aggiunto domani al profilo entra da solo nell'impronta", f_d != f0
      and riuso.impronta(doc, prof, opts) != f_d)
del prof.campo_di_domani
doc.layers[1].campo_di_domani = "a"
check("A5b …e uno aggiunto a un livello o a una forma", riuso.impronta(doc, prof, opts) != f0)
del doc.layers[1].campo_di_domani
doc.shapes[0].campo_di_domani = 1.5
check("A5c …a una forma", riuso.impronta(doc, prof, opts) != f0)
del doc.shapes[0].campo_di_domani
check("A5d tolti i campi di prova l'impronta è quella di partenza", riuso.impronta(doc, prof, opts) == f0)


def cambia(fai, disfa=None):
    """True se fai() cambia l'impronta e (se c'è) disfa() la riporta a quella di partenza."""
    fai()
    diversa = riuso.impronta(doc, prof, opts) != f0
    if disfa is not None:
        disfa()
        return diversa and riuso.impronta(doc, prof, opts) == f0
    return diversa


s0, s1, s2 = doc.shapes
tf0 = QTransform(s0.tf)
check("A6 forma spostata di 0,001 mm", cambia(lambda: s0.apply(spostata(0.001, 0)), lambda: s0.set_transform(tf0)))
check("A6b forma ruotata", cambia(lambda: s0.apply(QTransform().rotate(0.01)), lambda: s0.set_transform(tf0)))
check("A6c forma su un altro livello", cambia(lambda: setattr(s0, "layer", 2), lambda: setattr(s0, "layer", 1)))
check("A6d forma nascosta", cambia(lambda: setattr(s0, "hidden", True), lambda: setattr(s0, "hidden", False)))
check("A6e misure della forma", cambia(lambda: setattr(s0, "w", 30.001), lambda: setattr(s0, "w", 30.0)))
check("A6f ordine delle forme", cambia(lambda: doc.shapes.reverse(), lambda: doc.shapes.reverse()))
extra = RectShape(5, 5)
check("A6g forma aggiunta e tolta", cambia(lambda: doc.shapes.append(extra), lambda: doc.shapes.remove(extra)))
qp0 = QPainterPath(s2.qpath)


def nodo():
    q = QPainterPath(s2.qpath)
    q.setElementPositionAt(1, 25.001, 0.0)
    s2.qpath = q


check("A6h nodo di un tracciato spostato di 0,001 mm", cambia(nodo, lambda: setattr(s2, "qpath", qp0)))
id0 = s0.id
check("A6i identificativo della forma (conta per «solo gli oggetti selezionati»)",
      cambia(lambda: setattr(s0, "id", "altro"), lambda: setattr(s0, "id", id0)))
grp = GroupShape([s0, s1])


def raggruppa():
    doc.plates[0].shapes[:] = [grp, s2]


def sgruppa():
    doc.plates[0].shapes[:] = [s0, s1, s2]


check("A6j due forme messe in un gruppo", cambia(raggruppa, sgruppa))
check("A6k forma dentro un gruppo spostata", (raggruppa(), riuso.impronta(doc, prof, opts))[1]
      != (s1.apply(spostata(0.001, 0)), riuso.impronta(doc, prof, opts))[1])
sgruppa()
s1.set_transform(spostata(80, 40))
check("A6l dopo le prove sulle forme l'impronta è quella di partenza", riuso.impronta(doc, prof, opts) == f0)
txt = TextShape("Ciao", "Arial", 10.0)
doc.shapes.append(txt)
f_t = riuso.impronta(doc, prof, opts)
txt.text = "Ciao!"
f_t2 = riuso.impronta(doc, prof, opts)
txt.letter_spacing = 0.3
check("A7 testo: scritta e spaziatura delle lettere (attributo con il trattino basso)", f_t != f0 and f_t2 != f_t
      and riuso.impronta(doc, prof, opts) != f_t2)
txt.letter_spacing = 0.0
vera_car = riuso._caratteri
riuso._caratteri = lambda: vera_car() + ("Carattere Nuovo",)
f_car = riuso.impronta(doc, prof, opts)
doc.shapes.remove(txt)
f_car2 = riuso.impronta(doc, prof, opts)
riuso._caratteri = vera_car
check("A7b un carattere installato a programma aperto cambia l'impronta dei disegni con testi, non degli altri",
      f_car != f_t2 and f_car2 == f0, (f_car != f_t2, f_car2 == f0))
doc.shapes.append(txt)

# orologio
esiti = []
for scritta in ("{ORA}", "ore { ora }", "{data}", "Anno {ANNO}", "{ Data }"):
    txt.text = scritta
    try:
        riuso.impronta(doc, prof, opts)
        esiti.append(scritta)
    except riuso.NonRiusabile:
        pass
check("A8 {ORA}, {DATA}, {ANNO} (anche minuscoli e con gli spazi): mai riuso", not esiti, esiti)
txt.text = "N. {N:3} {Nome} {ORARIO} {DATABASE}"
try:
    f_n = riuso.impronta(doc, prof, opts)
except riuso.NonRiusabile:
    f_n = None
check("A8b {N}, colonne del CSV e parole che cominciano come ORA e DATA si possono riusare", f_n is not None)
stato0 = copy.deepcopy(variables.STATE)
variables.STATE["serial"] += 1
f_n2 = riuso.impronta(doc, prof, opts)
variables.STATE["serial"] -= 1
variables.STATE["step"] = 5
f_n3 = riuso.impronta(doc, prof, opts)
variables.STATE["step"] = stato0["step"]
variables.STATE["rows"] = [{"Nome": "Ada"}, {"Nome": "Bea"}]
f_n4 = riuso.impronta(doc, prof, opts)
variables.STATE["row"] = 1
f_n5 = riuso.impronta(doc, prof, opts)
variables.STATE["rows"][1]["Nome"] = "Lea"
f_n6 = riuso.impronta(doc, prof, opts)
variables.STATE.update(copy.deepcopy(stato0))
check("A9 testo variabile: numero di serie, passo, righe del CSV, riga corrente, una cella cambiata",
      len({f_n, f_n2, f_n3, f_n4, f_n5, f_n6}) == 6 and riuso.impronta(doc, prof, opts) == f_n)
doc.shapes.remove(txt)

# foto
img = Image.new("L", (40, 30), 128)
doc.images["foto1"] = img
ph = ImageShape("foto1", 40.0, 30.0, layer=0)
doc.shapes.append(ph)
doc.layer(0).mode = "image"
f_i = riuso.impronta(doc, prof, opts)
img.putpixel((3, 3), 127)
f_i2 = riuso.impronta(doc, prof, opts)
doc.images["foto1"] = Image.new("L", (40, 30), 128)
f_i3 = riuso.impronta(doc, prof, opts)
doc.images["foto1"] = Image.new("L", (30, 40), 128)
f_i4 = riuso.impronta(doc, prof, opts)
doc.images["foto1"] = Image.new("RGBA", (40, 30), (128, 128, 128, 255))
f_i5 = riuso.impronta(doc, prof, opts)
ph.brightness = 5.0
f_i6 = riuso.impronta(doc, prof, opts)
del doc.images["foto1"]
f_i7 = riuso.impronta(doc, prof, opts)
check("A10 foto: un pixel cambiato sul posto, foto sostituita di pari misura (pixel uguali = stessa impronta), "
      "girata, a colori, luminosità, foto mancante", f_i != f0 and f_i2 != f_i and f_i3 == f_i
      and len({f_i, f_i2, f_i4, f_i5, f_i6, f_i7}) == 6, (f_i3 == f_i,))
doc.images["altra"] = Image.new("L", (10, 10), 0)
check("A10b una foto che nessuna forma del piano usa non conta", riuso.impronta(doc, prof, opts) == f_i7)
doc.shapes.remove(ph)
doc.images.clear()
del doc.layers[0]
check("A10c tolta la foto l'impronta è quella di partenza", riuso.impronta(doc, prof, opts) == f0)

# curva di un materiale imparato
vera_get = burn_curve.get


class CurvaFinta:
    def __init__(self, v):
        self.ok, self.punti = True, [0.0, v, 1.0]


burn_curve.get = lambda nome: CurvaFinta(0.5) if nome == "Betulla" else None
doc.layers[1].burn_curve = "Betulla"
f_c = riuso.impronta(doc, prof, opts)
burn_curve.get = lambda nome: CurvaFinta(0.6) if nome == "Betulla" else None
f_c2 = riuso.impronta(doc, prof, opts)
burn_curve.get = lambda nome: None
f_c3 = riuso.impronta(doc, prof, opts)
burn_curve.get = vera_get
doc.layers[1].burn_curve = ""
check("A11 curva del materiale imparato: aggiornata con una foto nuova, eliminata", len({f0, f_c, f_c2, f_c3}) == 4)

# lingua, versione
i18n.set_language("en")
f_en = riuso.impronta(doc, prof, opts)
i18n.set_language("it")
import freelasercut  # noqa: E402

v0 = freelasercut.__version__
freelasercut.__version__ = v0 + ".1"
f_v = riuso.impronta(doc, prof, opts)
freelasercut.__version__ = v0
check("A12 lingua e versione del programma", f_en != f0 and f_v != f0 and riuso.impronta(doc, prof, opts) == f0)

# piani di lavoro
doc.plates.append(Plate([RectShape(9, 9)], "Secondo"))
f_p = riuso.impronta(doc, prof, opts)
doc.plates[1].shapes[0].apply(spostata(1, 1))
f_p2 = riuso.impronta(doc, prof, opts)
doc.current = 1
f_p3 = riuso.impronta(doc, prof, opts)
doc.plates[1].name = "Altro nome"
f_p4 = riuso.impronta(doc, prof, opts)
doc.current = 0
del doc.plates[1]
check("A13 piani di lavoro: piano aggiunto, altro piano attivo, piano attivo rinominato cambiano l'impronta; una "
      "forma spostata su un piano non attivo no (non entra nel lavoro)", f_p != f0 and f_p2 == f_p and f_p3 != f_p
      and f_p4 != f_p3 and riuso.impronta(doc, prof, opts) == f0)
nome0 = doc.name
doc.name = "Altro"
f_nm = riuso.impronta(doc, prof, opts)
doc.name = nome0
doc.zones = [{"x": 1.0}]
f_z = riuso.impronta(doc, prof, opts)
doc.zones = []
check("A13b nome del progetto e ogni altro attributo del documento", f_nm != f0 and f_z != f0)


# tipi sconosciuti: niente riuso
def rifiuta(valore):
    prof.strano = valore
    try:
        riuso.impronta(doc, prof, opts)
        return False
    except riuso.NonRiusabile:
        return True
    finally:
        del prof.strano


class DiFuori:  # classe di una prova: ammessa
    def __init__(self):
        self.a = 1


giro = []
giro.append(giro)
check("A14 un dato di un tipo che non si conosce (oggetto di Qt, funzione, classe, struttura che torna su se stessa, "
      "oggetto di un'altra libreria): niente riuso", rifiuta(QWidget()) and rifiuta(lambda: 0) and rifiuta(Document)
      and rifiuta(giro) and rifiuta(io.StringIO()) and rifiuta(object()) and rifiuta({"k": [1, {"z": QWidget()}]}))
prof.strano = DiFuori()
f_s = riuso.impronta(doc, prof, opts)
prof.strano.a = 2
f_s2 = riuso.impronta(doc, prof, opts)
del prof.strano
check("A14b un oggetto del programma entra attributo per attributo", f_s != f0 and f_s2 != f_s)


def imp(v):
    x = riuso._Impronta()
    x.metti(v)
    return x.h.digest()


diversi = [1, 1.0, True, "1", b"1", [1], (1,), {1: None}, {1}, None, 0, 0.0, -0.0, False, "", [], (), {},
           ["ab", "c"], ["a", "bc"], [["a"], "b"], ["a", ["b"]], [1, [2, 3]], [[1, 2], 3], {"a": 1, "b": 2},
           {"b": 2, "a": 1}, float("nan"), float("inf"), 10 ** 30, "é", "é"]
check("A15 valori che si somigliano hanno impronte diverse (1, 1.0, True, «1», elenchi annidati in modo diverso…)",
      len({imp(v) for v in diversi}) == len(diversi), len({imp(v) for v in diversi}))
import numpy as np  # noqa: E402

check("A15b insiemi senza ordine, array con forma e tipo, numeri di numpy",
      imp({3, 1, 2}) == imp({2, 3, 1}) and imp(np.zeros((2, 3))) != imp(np.zeros((3, 2)))
      and imp(np.zeros(4, np.float32)) != imp(np.zeros(2, np.float64)) and imp(np.float64(1.5)) != imp(1.5)
      and imp(np.arange(6)) == imp(np.arange(6).copy()) and imp(np.arange(6)[::2]) == imp(np.array([0, 2, 4])))

# ogni tipo di forma del programma, anche dopo salva e riapri
from freelasercut.core.document import CodeShape, PolygonShape, SpecialShape, TextPathShape  # noqa: E402

tutte = Document()
curva = PathShape(qp0).to_dict()["p"]
forme = [RectShape(20, 10), EllipseShape(12, 8), PolygonShape(15, 15, sides=5, star=0.4), PathShape(qp0),
         TextShape("Prova N {N}", "Arial", 9.0), SpecialShape("arrow", 20.0, 12.0),
         CodeShape("qr", "https://esempio.it/{N:3}", 25.0), GroupShape([RectShape(4, 4), EllipseShape(5, 5)])]
forme.append(TextPathShape("Lungo la curva", "Arial", 6.0, curve=PathShape(qp0).params()["elements"]))
for i, s_ in enumerate(forme):
    s_.set_transform(spostata(10 + 40 * (i % 4), 10 + 45 * (i // 4)))
    tutte.plates[0].shapes.append(s_)
tutte.images["foto"] = Image.new("L", (30, 20), 100)
fo = ImageShape("foto", 30.0, 20.0, layer=0)
fo.clip = [[[(0.0, 0.0), (30.0, 0.0), (15.0, 20.0)]]]
fo.set_transform(spostata(200, 100))
tutte.plates[0].shapes.append(fo)
tutte.layer(0).mode = "image"
forme[0].ties = [{"axis": "x", "ref": forme[1].id, "d": 5.0}]
try:
    f_tutte = riuso.impronta(tutte, prof, opts)
    j_tutte = gcode.generate(tutte, prof, opts)
    f_tutte2 = riuso.impronta(tutte, prof, opts)
    motivo = ""
except riuso.NonRiusabile as exc:
    f_tutte = f_tutte2 = j_tutte = None
    motivo = str(exc)
check(f"A17 un disegno con ogni tipo di forma ({len(forme) + 1}: rettangolo, ellisse, poligono, tracciato, testo, "
      "forma speciale, codice QR, gruppo, testo su tracciato, foto ritagliata) ha un'impronta, la stessa prima e dopo "
      "la preparazione", f_tutte is not None and f_tutte == f_tutte2 and j_tutte is not None and len(j_tutte.lines) > 50,
      motivo)
percorso = os.path.join(_T, "tutte.flcut")
tutte.save(percorso)
riaperto = Document.load(percorso, keep_variables=True)
try:
    f_ria = riuso.impronta(riaperto, prof, opts)
    j_ria = gcode.generate(riaperto, prof, opts)
    stabile = riuso.impronta(riaperto, prof, opts) == f_ria
    motivo = ""
except riuso.NonRiusabile as exc:
    f_ria, j_ria, stabile, motivo = None, None, False, str(exc)
tp = forme[-1]
f_base = riuso.impronta(tutte, prof, opts)  # dopo il salvataggio il documento ha il nome e il percorso del file
tp.offset += 1.0
f_tp = riuso.impronta(tutte, prof, opts)
tp.offset -= 1.0
tp.curve = list(tp.curve[:-1])
f_tp2 = riuso.impronta(tutte, prof, opts)
tp.curve = PathShape(qp0).params()["elements"]
check("A17c testo su tracciato: scostamento e curva cambiano l'impronta; il resoconto dell'adattamento, che il "
      "programma riscrive a ogni calcolo, no", len(tp.curve) >= 3 and f_tp != f_base and f_tp2 != f_base
      and riuso.impronta(tutte, prof, opts) == f_base and hasattr(tp, "fit_info"),
      (len(tp.curve), f_tp != f_base, f_tp2 != f_base, hasattr(tp, "fit_info")))
check("A17b lo stesso disegno salvato e riaperto: impronta calcolabile e stabile, lavoro con le stesse righe",
      f_ria is not None and stabile and j_ria is not None and j_ria.lines == j_tutte.lines, motivo)

# ============================================================================ B. memoria
print("B. Memoria")
job = gcode.generate(doc, prof, opts)
fresco = gcode.generate(doc, prof, opts)
mem = riuso.Memoria()
k = mem.calcola(doc, prof, opts)
check("B1 lavoro messo da parte", k == f0 and mem.tieni(k, job, job.preview, job.out_to_bed, 500.0)
      and mem.prendi(b"x" * 20) is None and mem.prendi(None) is None)
job.lines.append("G1 X999")
job.lines[3] = "M3 S1000"
job.warnings.append("sporco")
job.layers[0].speed = 1.0
job.preview.shift(7.0, 7.0)
job.bounds.setWidth(1.0)
job.seconds = 0.0
a1, pv1, off1 = mem.prendi(k)
check("B2 chi ha preparato il lavoro lo modifica dopo (righe, avvisi, livelli, anteprima, ingombro): quello tenuto "
      "da parte resta identico a uno preparato da zero", not riuso.differenze(a1, fresco) and pv1 is a1.preview
      and off1 == tuple(fresco.out_to_bed), riuso.differenze(a1, fresco))
a1.lines.insert(0, "M3 S1000")
a1.lines.sort()
a1.warnings.clear()
a1.preview.segs[:] = 0.0
a1.preview.shift(3.0, 0.0)
a1.bounds.moveLeft(-50.0)
a1.pauses.append({"index": 1})
a2, pv2, _ = mem.prendi(k)
check("B3 chi riceve il lavoro riusato lo modifica: il prossimo che lo chiede lo riceve pulito",
      not riuso.differenze(a2, fresco) and a2 is not a1 and a2.lines is not a1.lines and isinstance(a2.lines, list)
      and isinstance(mem._lavoro.lines, tuple), riuso.differenze(a2, fresco))
check("B3b contati i riusi e le preparazioni", mem.riusi == 2 and mem.preparati == 1)
mem.butta()
check("B4 memoria buttata: niente da riusare", mem.prendi(k) is None)
mem.ms_impronta = 900.0
check("B5 impronta più lenta di metà della preparazione (e oltre 60 ms): per questo disegno non si riusa più",
      mem.tieni(k, fresco, fresco.preview, fresco.out_to_bed, 1000.0) is False and mem.sospeso
      and mem.calcola(doc, prof, opts) is None and mem.prendi(k) is None)
mem.disegno_cambiato()
check("B5b al disegno cambiato si riprova", mem.calcola(doc, prof, opts) == f0 and not mem.sospeso)
mem.ms_impronta = 40.0
check("B5c impronta di 40 ms su una preparazione di 10 ms: si tiene (sotto 60 ms non pesa)",
      mem.tieni(k, fresco, fresco.preview, fresco.out_to_bed, 10.0) is True)
vero_dc = copy.deepcopy


def senza_memoria(*a, **kw):
    raise MemoryError


riuso.copy.deepcopy = senza_memoria
try:
    r_mem = mem.prendi(k)
    t_mem = mem.tieni(k, fresco, fresco.preview, fresco.out_to_bed, 500.0)
finally:
    riuso.copy.deepcopy = vero_dc
check("B6 memoria del computer finita durante la copia: niente riuso, niente errore, memoria liberata",
      r_mem is None and t_mem is False and mem.chiave is None)
txt.text = "{ORA}"
doc.shapes.append(txt)
check("B7 disegno con l'ora: nessuna impronta, e il motivo resta scritto", mem.calcola(doc, prof, opts) is None
      and "ora" in mem.ultimo_motivo and mem.rinunce >= 1)
doc.shapes.remove(txt)
rot = gcode.generate(doc, prof, opts)
piatto = gcode.generate(doc, prof, opts)
mem.tieni(f0, rot, piatto.preview, (3.0, 4.0), 500.0)
b1, pvb, offb = mem.prendi(f0)
check("B8 anteprima diversa da quella del lavoro (rotativo): tenuta e resa in copia anche lei",
      pvb is not b1.preview and pvb is not piatto.preview and not riuso.differenze(pvb, piatto.preview)
      and offb == (3.0, 4.0))
buf = io.StringIO()
with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(io.StringIO()):
    try:
        riuso.segnala_diverso("prova", ["riga 3"])
        alzata = False
    except riuso.RiusoDiverso:
        alzata = True
check("B9 una differenza trovata nelle prove ferma la suite: eccezione, scritta di allarme nell'uscita, elenco",
      alzata and "RIUSO DIVERSO" in buf.getvalue() and len(riuso.DIVERSI) == 1)
riuso.DIVERSI.clear()
sys.path.insert(0, os.path.join(ROOT, "tests"))
import run_tests as rt  # noqa: E402

check("B9b il lanciatore delle prove accende il confronto e considera fallita la suite con quella scritta",
      rt._failed(0, "  OK  tutto\nRIUSO DIVERSO in build_job: x\n") and not rt._failed(0, "  OK  tutto\n")
      and 'env.setdefault("FLC_PROVA_RIUSO", "1")' in open(os.path.join(ROOT, "tests", "run_tests.py"),
                                                           encoding="utf-8").read())

# ============================================================================ C. finestra vera
print("C. Finestra")
w = mw.MainWindow()
w.show()
spin(0.3)
ed, lp, ctl = w.editor, w.laser, w.ctl
lp.verify_first.setChecked(False)
r1 = RectShape(30, 20)
r1.set_transform(spostata(30, 30))
e1 = EllipseShape(18, 18)
e1.set_transform(spostata(90, 50))
e1.layer = 2
ed.add([r1, e1])
spin(0.1)
PREP = [0]
_vero_prep = mw.MainWindow._prepare_job


def _conta_prep(self, opts_, dots=0.0):
    PREP[0] += 1
    return _vero_prep(self, opts_, dots)


mw.MainWindow._prepare_job = _conta_prep


def preparazioni(fai):
    n0 = PREP[0]
    out = fai()
    return PREP[0] - n0, out


def da_zero():
    o = w.job_options()
    f = gcode.generate(ed.doc, w.profile, o)
    f.zone_assoluto, f.zone_rotativo = o.start_from == "absolute", bool(o.rotary)  # come li mette build_job
    return f


DIFF = []


def identico(job_):
    """Il lavoro avuto è uguale a uno preparato adesso da zero (righe, ingombri, avvisi, tempi, anteprima)."""
    if job_ is None:
        return False
    DIFF[:] = riuso.differenze(job_, da_zero())
    return not DIFF


n, j1 = preparazioni(w.build_job)
n2, j2 = preparazioni(w.build_job)
n3, j3 = preparazioni(w.build_job)
check("C1 tre preparazioni di fila senza cambiare niente: una vera, due riusi, lavori identici e ognuno con le sue "
      "righe", (n, n2, n3) == (1, 0, 0) and identico(j2) and identico(j3) and j2 is not j1 and j3.lines is not j2.lines
      and w.job is j3 and w.job_preview is j3.preview, (n, n2, n3))
ctl.connect_port(SIM_PORT)
check("C2 collegato al simulatore", until(lambda: ctl.connected and ctl.last_status.get("state") == "Idle", 15))
spin(0.5)
w.build_job()
r0 = w._riuso.riusi


def contorno():
    w.frame_job("box")
    until(lambda: ctl.last_status.get("state") in ("Run", "Jog"), 3)
    until(lambda: ctl.last_status.get("state") == "Idle", 30)
    spin(0.2)


n_c = preparazioni(lambda: [contorno() for _ in range(3)])[0]
check("C3 Contorno tre volte: nessuna preparazione in più", n_c == 0 and w._riuso.riusi >= r0 + 3, (n_c, w._riuso.riusi))
_vero_dlg = mw.PreviewDialog.exec
mw.PreviewDialog.exec = lambda self: 0
n_a = preparazioni(w.preview_job)[0]
mw.PreviewDialog.exec = _vero_dlg
n_k = preparazioni(contorno)[0]
inviate = []
n_s = preparazioni(w.start_job)[0]
partito = until(lambda: ctl.job_active, 5)
from freelasercut.grbl import _clean_lines_index  # noqa: E402

atteso = list(_clean_lines_index(da_zero().lines)[0])
mandate = list(ctl.job_lines)
finito = until(lambda: not ctl.job_active, 60)
spin(0.5)
check("C4 Anteprima → Contorno → Avvio: nessuna preparazione in più, e alla macchina vanno le righe del lavoro "
      "preparato da zero, nello stesso ordine", (n_a, n_k, n_s) == (0, 0, 0) and partito and finito
      and mandate == atteso, (n_a, n_k, n_s, partito, finito, len(inviate), len(mandate), len(atteso)))
until(lambda: ctl.last_status.get("state") == "Idle", 20)
spin(0.5)
n_s2 = preparazioni(w.build_job)[0]
check("C5 dopo il lavoro finito, senza testo variabile: il lavoro è ancora quello (nessuna preparazione)",
      n_s2 == 0 and identico(w.job), n_s2)
ctl.disconnect_port()
until(lambda: not ctl.connected, 5)
spin(0.3)


def nuovo_poi_riuso(nome, fai, disfa=None):
    """Il cambiamento fatto di nascosto (nessun avviso al programma) deve dare un lavoro NUOVO e uguale a quello
    preparato da zero; subito dopo, senza cambi, un riuso identico. disfa: riporta com'era (altro lavoro nuovo)."""
    w.build_job(show=False)
    fai()
    n_, j_ = preparazioni(lambda: w.build_job(show=False))
    ok = n_ == 1 and identico(j_)
    n_r, j_r = preparazioni(lambda: w.build_job(show=False))
    ok = ok and n_r == 0 and identico(j_r)
    info = (n_, n_r)
    if disfa is not None:
        disfa()
        n_d, j_d = preparazioni(lambda: w.build_job(show=False))
        ok = ok and n_d == 1 and identico(j_d)
        info += (n_d,)
    check(nome, ok, info + tuple(DIFF[:2]))
    return ok


doc = ed.doc
tf_r1 = QTransform(r1.tf)
nuovo_poi_riuso("C6 forma spostata di 0,001 mm senza avvisare", lambda: r1.apply(spostata(0.001, 0)),
                lambda: r1.set_transform(tf_r1))
nuovo_poi_riuso("C6b forma ruotata", lambda: r1.apply(QTransform().rotate(3)), lambda: r1.set_transform(tf_r1))
nuovo_poi_riuso("C6c forma su un altro livello", lambda: setattr(r1, "layer", 2), lambda: setattr(r1, "layer", 1))
nuovo_poi_riuso("C6d forma nascosta", lambda: setattr(r1, "hidden", True), lambda: setattr(r1, "hidden", False))
nuovo_poi_riuso("C6e ordine delle forme", lambda: doc.shapes.reverse(), lambda: doc.shapes.reverse())
r_extra = RectShape(8, 8)
r_extra.set_transform(spostata(150, 150))
nuovo_poi_riuso("C6f forma aggiunta e tolta", lambda: doc.shapes.append(r_extra), lambda: doc.shapes.remove(r_extra))
for campo, val in (("speed", 1234.0), ("power_max", 37.0), ("passes", 3), ("mode", "fill"), ("air", False),
                   ("kerf", 0.2), ("output", False), ("priority", 7), ("constant_power", True)):
    prima = getattr(doc.layers[1], campo)
    if prima == val:
        val = altro(prima)
    nuovo_poi_riuso(f"C7 livello: {campo}", lambda c=campo, v=val: setattr(doc.layers[1], c, v),
                    lambda c=campo, p=prima: setattr(doc.layers[1], c, p))
doc.layers[2].mode = "fill"
nuovo_poi_riuso("C7b livello a riempimento: interlinea", lambda: setattr(doc.layers[2], "interval", 0.25),
                lambda: setattr(doc.layers[2], "interval", 0.1))
doc.layers[2].mode = "line"
p = w.profile
for campo, val in (("invert_x", True), ("invert_y", True), ("bed_x", 410.0), ("s_max", 255.0), ("max_rate_x", 3000.0),
                   ("accel_x", 123.0), ("job_start", "M98"), ("job_end", "M99"), ("slow_travel", True),
                   ("park_after_home", "c"), ("name", "Altra macchina")):
    prima = getattr(p, campo)
    if prima == val:
        val = altro(prima)
    nuovo_poi_riuso(f"C8 profilo della macchina: {campo}", lambda c=campo, v=val: setattr(p, c, v),
                    lambda c=campo, q=prima: setattr(p, c, q))
# opzioni dal pannello
for nome, casella in (("torna al punto di partenza", lp.finish_origin), ("ottimizza", lp.optimize)):
    nuovo_poi_riuso(f"C9 opzione «{nome}»", lambda c=casella: c.setChecked(not c.isChecked()),
                    lambda c=casella: c.setChecked(not c.isChecked()))
p.park_after_home = "c"
nuovo_poi_riuso("C9b «a fine lavoro la testa va al parcheggio»", lambda: lp.finish_park.setChecked(True),
                lambda: lp.finish_park.setChecked(False))
p.park_after_home = ""
lp.only_sel.setChecked(True)
ed.select([r1])
nuovo_poi_riuso("C9c «solo gli oggetti selezionati»: selezione cambiata", lambda: ed.select([e1]),
                lambda: ed.select([r1]))
lp.only_sel.setChecked(False)
ed.select([])
# partenza dalla testa: la testa si sposta
w.canvas.set_head(100.0, 100.0)
lp.start_from.setCurrentIndex(lp.start_from.findData("current"))
spin(0.05)
nuovo_poi_riuso("C10 partenza dalla testa: testa spostata di 0,1 mm", lambda: w.canvas.set_head(100.1, 100.0),
                lambda: w.canvas.set_head(100.0, 100.0))
nuovo_poi_riuso("C10b punto dei 9 pallini", lambda: lp.anchor.setValue(4), lambda: lp.anchor.setValue(0))
lp.start_from.setCurrentIndex(lp.start_from.findData("origin"))
spin(0.05)
wco0 = list(ctl._wco)
nuovo_poi_riuso("C10c partenza dall'origine utente: origine spostata sulla scheda",
                lambda: setattr(ctl, "_wco", [wco0[0] + 5.0, wco0[1] + 2.0, 0.0]), lambda: setattr(ctl, "_wco", wco0))
lp.start_from.setCurrentIndex(lp.start_from.findData("absolute"))
spin(0.05)
p.no_g55 = True
nuovo_poi_riuso("C10d scheda senza G55: spostamento G54 letto dalla scheda cambiato",
                lambda: setattr(ctl, "_wco", [wco0[0] + 1.0, wco0[1], 0.0]), lambda: setattr(ctl, "_wco", wco0))
p.no_g55 = False
# testo variabile
tv = TextShape("N. {N:3}", "Arial", 8.0)
tv.set_transform(spostata(40, 120))
doc.shapes.append(tv)
nuovo_poi_riuso("C11 testo variabile: numero di serie avanzato (come a fine lavoro)", lambda: variables.advance(1))
tv.text = "Ore {ORA}"
n_o1 = preparazioni(lambda: w.build_job(show=False))[0]
n_o2, j_o = preparazioni(lambda: w.build_job(show=False))
check("C11b disegno con l'ora: si prepara ogni volta", (n_o1, n_o2) == (1, 1) and j_o is not None, (n_o1, n_o2))
doc.shapes.remove(tv)
# rotativo
nuovo_poi_riuso("C12 rotativo acceso e spento", lambda: w.qs.setValue("rotary_on", "true"),
                lambda: w.qs.setValue("rotary_on", "false"))
w.qs.setValue("rotary_on", "true")
nuovo_poi_riuso("C12b rotativo: diametro dell'oggetto", lambda: w.qs.setValue("rotary_object_d", 81.0),
                lambda: w.qs.setValue("rotary_object_d", 70.0))
w.build_job()
n_rr, j_rr = preparazioni(w.build_job)
check("C12c con il rotativo l'anteprima è quella del disegno piatto anche nel riuso", n_rr == 0
      and w.job_preview is not j_rr.preview and identico(j_rr)
      and not riuso.differenze(w.job_preview, gcode.generate(doc, w.profile, dataclasses.replace(
          w.job_options(), rotary=None)).preview))
w.qs.setValue("rotary_on", "false")
# foto
foto = Image.new("L", (60, 40), 90)
doc.images["f1"] = foto
ish = ImageShape("f1", 30.0, 20.0, layer=0)
ish.set_transform(spostata(200, 40))
doc.shapes.append(ish)
doc.layer(0).mode = "image"
nuovo_poi_riuso("C13 foto: un pixel ritoccato sul posto", lambda: foto.putpixel((5, 5), 200),
                lambda: foto.putpixel((5, 5), 90))
nuovo_poi_riuso("C13b foto: sostituita con una di pari misura", lambda: doc.images.__setitem__(
    "f1", Image.new("L", (60, 40), 30)), lambda: doc.images.__setitem__("f1", foto))
nuovo_poi_riuso("C13c foto: luminosità", lambda: setattr(ish, "brightness", 12.0),
                lambda: setattr(ish, "brightness", 0.0))
w.build_job(show=False)
n_cp, j_cp = preparazioni(lambda: w.build_job(show=False, compact=True))
n_cp2 = preparazioni(lambda: w.build_job(show=False, compact=True))[0]
n_cp3 = preparazioni(lambda: w.build_job(show=False))[0]
check("C13d «Compatta» è un altro lavoro: preparato, poi riusato; tornando al normale si prepara",
      (n_cp, n_cp2, n_cp3) == (1, 0, 1), (n_cp, n_cp2, n_cp3))
doc.shapes.remove(ish)
doc.images.clear()
# piani di lavoro
doc.plates.append(Plate([RectShape(12, 12)], "Due"))
nuovo_poi_riuso("C14 altro piano di lavoro attivo", lambda: setattr(doc, "current", 1),
                lambda: setattr(doc, "current", 0))
del doc.plates[1]
# lingua
nuovo_poi_riuso("C15 lingua cambiata (commenti e avvisi del lavoro sono tradotti)", lambda: i18n.set_language("en"),
                lambda: i18n.set_language("it"))

# annulla / rifai dall'editor (qui il programma viene avvisato: la memoria si libera, il lavoro si rifà)
w.build_job(show=False)
ed.select([r1])
ed.transform(spostata(2, 0))
ed.undo()
n_u, j_u = preparazioni(lambda: w.build_job(show=False))
check("C16 dopo una modifica annullata dall'editor il lavoro si prepara ed è giusto", n_u == 1 and identico(j_u), n_u)
ed.select([])
r1 = next(s_ for s_ in doc.shapes if isinstance(s_, RectShape))  # Annulla rimette copie: le forme sono oggetti nuovi
e1 = next(s_ for s_ in doc.shapes if isinstance(s_, EllipseShape))
tf_r1 = QTransform(r1.tf)

# annullamento e memoria finita
w.build_job(show=False)
r1.apply(spostata(1, 0))
_vero_gen = gcode.generate


def _annullata(*a, **kw):
    raise busy.Cancelled()


gcode.generate = _annullata
n_an, j_an = preparazioni(lambda: w.build_job(show=False))
gcode.generate = _vero_gen
n_an2, j_an2 = preparazioni(lambda: w.build_job(show=False))
check("C17 preparazione annullata: niente lavoro e niente tenuto; la volta dopo si prepara, giusto",
      j_an is None and n_an == 1 and n_an2 == 1 and identico(j_an2), (n_an, n_an2))
r1.apply(spostata(1, 0))


def _senza_mem(*a, **kw):
    raise MemoryError


gcode.generate = _senza_mem
n_mm, j_mm = preparazioni(lambda: w.build_job(show=False))
gcode.generate = _vero_gen
check("C17b memoria finita mentre si prepara: niente lavoro, e anche quello tenuto da parte viene liberato",
      j_mm is None and w._riuso.chiave is None and identico(w.build_job(show=False)))
r1.set_transform(tf_r1)


# un dato cambia MENTRE si prepara (la finestra resta viva): il lavoro non si tiene
def _cambia_sotto(*a, **kw):
    out = _vero_gen(*a, **kw)
    w.profile.s_max += 1.0  # arrivato dalla scheda a metà preparazione
    return out


w.build_job(show=False)
r1.apply(spostata(0.5, 0))
gcode.generate = _cambia_sotto
n_cs, j_cs = preparazioni(lambda: w.build_job(show=False))
gcode.generate = _vero_gen
tenuto_cs = w._riuso.chiave
n_cs2, j_cs2 = preparazioni(lambda: w.build_job(show=False))
check("C18 un dato cambiato mentre si preparava: quel lavoro non si tiene, la volta dopo si prepara con i dati veri",
      n_cs == 1 and tenuto_cs is None and n_cs2 == 1 and identico(j_cs2), (n_cs, tenuto_cs is None, n_cs2))
r1.set_transform(tf_r1)

# chi riceve il lavoro lo modifica
ja = w.build_job()
ja.lines.append("G1 X999 S1000")
ja.lines[2] = "M3 S1000"
ja.warnings.append("x")
ja.preview.shift(9.0, 9.0)
ja.bounds.setHeight(0.5)
n_jb, jb = preparazioni(w.build_job)
check("C19 il lavoro ricevuto viene modificato (righe, avvisi, anteprima spostata): il riuso dopo è pulito",
      n_jb == 0 and identico(jb) and "G1 X999 S1000" not in jb.lines)

# quello che si vede: anteprima sul piano, riepilogo, rombo, avviso «fuori dall'area»
w.build_job()
riepilogo = lp.summary.text()
n_items = len(w.canvas._preview_items)
w.canvas.clear_preview()
w.canvas.set_anchor_marker(None, None)
lp.summary.setText("—")
n_v, jv = preparazioni(w.build_job)
check("C20 nel riuso tornano anteprima sul piano, riepilogo e rombo della partenza come dopo una preparazione vera",
      n_v == 0 and len(w.canvas._preview_items) == n_items > 0 and lp.summary.text() == riepilogo
      and w._pv_sul_piano["pv"] is w.job_preview, (n_v, len(w.canvas._preview_items), n_items))
r1.set_transform(spostata(w.profile.bed_x - 10.0, 30))
w.build_job()
n_f, jf = preparazioni(w.build_job)
blocchi, _avvisi = w.preflight(jf)
check("C20b lavoro fuori dall'area: nel riuso l'avviso e il blocco dell'avvio restano", n_f == 0 and jf.out_of_area
      and jf.out_of_area in jf.warnings and "esce" in lp.summary.text() and any(jf.out_of_area == b for b in blocchi),
      (n_f, jf.out_of_area, jf.warnings, lp.summary.text()[:200], blocchi))
r1.set_transform(tf_r1)

# interruttore
check("C21 l'interruttore sta nelle Preferenze → Lavoro, acceso di serie, con la sua spiegazione",
      "job_reuse" in w.acts and w.acts["job_reuse"].isChecked()
      and "job_reuse" in open(os.path.join(ROOT, "freelasercut", "ui", "dialogs_prefs.py"), encoding="utf-8").read()
      and "job_reuse" in __import__("freelasercut.ui.help_texts", fromlist=["x"]).HELP)
w.build_job(show=False)
w.acts["job_reuse"].trigger()
n_i1 = preparazioni(lambda: w.build_job(show=False))[0]
n_i2, j_i = preparazioni(lambda: w.build_job(show=False))
check("C21b spento: si prepara ogni volta come prima, niente tenuto da parte, scelta ricordata",
      (n_i1, n_i2) == (1, 1) and w._riuso.chiave is None and identico(j_i)
      and w.qs.value("job_reuse") in (False, "false"), (n_i1, n_i2))
w.acts["job_reuse"].trigger()
n_i3 = preparazioni(lambda: w.build_job(show=False))[0]
n_i4 = preparazioni(lambda: w.build_job(show=False))[0]
check("C21c riacceso: una preparazione, poi riuso", (n_i3, n_i4) == (1, 0) and w.qs.value("job_reuse") in (True, "true"))

# il programma avvisato di una modifica libera la memoria
w.build_job(show=False)
tenuto = w._riuso.chiave is not None
w._doc_changed()
check("C22 alla modifica del disegno il lavoro tenuto da parte lascia la memoria", tenuto and w._riuso.chiave is None
      and w._riuso._lavoro is None)

# tempi
grande = [RectShape(4 + (i % 7), 3 + (i % 5)) if i % 2 else EllipseShape(4 + (i % 7), 3 + (i % 5)) for i in range(2000)]
for i, s in enumerate(grande):
    s.set_transform(spostata(5 + (i % 50) * 7.5, 5 + (i // 50) * 9.0))
    s.layer = 1 + i % 3
salvate = list(doc.shapes)
doc.plates[doc.current].shapes[:] = grande
jg = w.build_job(show=False)
ms = []
for _ in range(3):
    w._riuso.calcola(doc, w.profile, w.job_options())
    ms.append(w._riuso.ms_impronta)
n_g, jg2 = preparazioni(lambda: w.build_job(show=False))
os.environ["FLC_PROVA_RIUSO"] = "0"
t0 = time.perf_counter()
w.build_job(show=False)
t_riuso = (time.perf_counter() - t0) * 1000.0
os.environ["FLC_PROVA_RIUSO"] = "1"
print(f"      2000 forme: preparazione {jg.gen_ms:.0f} ms, impronta {min(ms):.1f} ms, riuso intero {t_riuso:.0f} ms")
# la proposta chiedeva 50 ms: qui il tetto è 150 perché i computer delle prove su GitHub sono più lenti di 2-3 volte
check("C23 disegno di 2000 forme: impronta sotto 150 ms (misurata sopra), riuso più svelto della preparazione, "
      "riuso non sospeso", n_g == 0 and min(ms) < 150.0 and t_riuso < jg.gen_ms and not w._riuso.sospeso,
      (min(ms), jg.gen_ms, t_riuso))
# il disegno della segnalazione: una sagoma grande a «riempimento offset» (preparazione lunga)
sagoma = RectShape(70, 125)
sagoma.radius = 12.0
sagoma.set_transform(spostata(40, 40))
sagoma.layer = 4
doc.plates[doc.current].shapes[:] = [sagoma]
doc.layer(4).mode = "offset_fill"
doc.layer(4).interval = 0.1
w._riuso.disegno_cambiato()
jo = w.build_job(show=False)
ms_o = []
for _ in range(3):
    w._riuso.calcola(doc, w.profile, w.job_options())
    ms_o.append(w._riuso.ms_impronta)
os.environ["FLC_PROVA_RIUSO"] = "0"
t0 = time.perf_counter()
n_o, jo2 = preparazioni(lambda: w.build_job(show=False))
t_o = (time.perf_counter() - t0) * 1000.0
os.environ["FLC_PROVA_RIUSO"] = "1"
print(f"      riempimento offset 70 × 125 mm: preparazione {jo.gen_ms:.0f} ms ({len(jo.lines)} righe), impronta "
      f"{min(ms_o):.2f} ms, riuso intero {t_o:.0f} ms")
check("C23b riempimento offset su una sagoma grande: l'impronta costa meno del 5 % della preparazione e il riuso "
      "meno di un quinto", n_o == 0 and min(ms_o) < 0.05 * jo.gen_ms and t_o < 0.2 * jo.gen_ms
      and jo2.lines == jo.lines, (min(ms_o), jo.gen_ms, t_o))
del doc.layers[4]
doc.plates[doc.current].shapes[:] = salvate

# ============================================================================ D. a caso
print("D. Sequenze a caso")
rnd = random.Random(2318)
quad = [RectShape(10, 8), EllipseShape(9, 9), RectShape(6, 14), EllipseShape(12, 5)]
for i, s in enumerate(quad):
    s.set_transform(spostata(30 + 40 * i, 40 + 10 * i))
    s.layer = 1 + i % 2
doc.plates[doc.current].shapes[:] = quad
lp.start_from.setCurrentIndex(lp.start_from.findData("absolute"))


def op_forma():
    s = rnd.choice(doc.shapes)
    s.apply(spostata(rnd.choice([0.001, -0.5, 3.0]), rnd.choice([0.0, 0.25])))


def op_gira():
    rnd.choice(doc.shapes).apply(QTransform().rotate(rnd.choice([1.0, -7.0])))


def op_livello_forma():
    rnd.choice(doc.shapes).layer = rnd.choice([1, 2, 3])


def op_nascondi():
    s = rnd.choice(doc.shapes)
    s.hidden = not s.hidden


def op_ordine():
    rnd.shuffle(doc.plates[doc.current].shapes)


def op_aggiungi():
    if len(doc.shapes) < 9:
        s = RectShape(rnd.uniform(3, 12), rnd.uniform(3, 12))
        s.set_transform(spostata(rnd.uniform(10, 300), rnd.uniform(10, 300)))
        doc.shapes.append(s)
    elif len(doc.shapes) > 2:
        doc.shapes.pop(rnd.randrange(len(doc.shapes)))


def op_livello():
    cs_ = doc.layer(rnd.choice([1, 2, 3]))
    campo = rnd.choice(["speed", "power_max", "passes", "mode", "air", "interval", "output", "kerf", "priority"])
    setattr(cs_, campo, {"speed": rnd.choice([600.0, 1500.0, 3000.0]), "power_max": rnd.choice([10.0, 55.0, 100.0]),
                         "passes": rnd.choice([1, 2]), "mode": rnd.choice(["line", "fill"]),
                         "air": rnd.random() < 0.5, "interval": rnd.choice([0.1, 0.2, 0.5]),
                         "output": rnd.random() < 0.85, "kerf": rnd.choice([0.0, 0.1]),
                         "priority": rnd.randrange(5)}[campo])


def op_profilo():
    campo = rnd.choice(["invert_x", "invert_y", "slow_travel", "s_max", "bed_y", "job_start"])
    setattr(w.profile, campo, {"invert_x": rnd.random() < 0.5, "invert_y": rnd.random() < 0.5,
                               "slow_travel": rnd.random() < 0.5, "s_max": rnd.choice([1000.0, 255.0]),
                               "bed_y": rnd.choice([400.0, 380.0]), "job_start": rnd.choice(["", "M98"])}[campo])


def op_opzioni():
    scelta = rnd.randrange(5)
    if scelta == 0:
        lp.start_from.setCurrentIndex(lp.start_from.findData(rnd.choice(["absolute", "current", "origin"])))
    elif scelta == 1:
        lp.anchor.setValue(rnd.randrange(9))
    elif scelta == 2:
        lp.finish_origin.setChecked(rnd.random() < 0.5)
    elif scelta == 3:
        lp.optimize.setChecked(rnd.random() < 0.5)
    else:
        w.canvas.set_head(rnd.choice([100.0, 100.1, 150.0]), rnd.choice([100.0, 120.0]))


def op_niente():
    pass


OPS = [op_forma, op_gira, op_livello_forma, op_nascondi, op_ordine, op_aggiungi, op_livello, op_livello, op_profilo,
       op_opzioni, op_opzioni, op_niente, op_niente, op_niente, op_niente]
male, passi = [], 0
riusi0, prep0 = w._riuso.riusi, PREP[0]
t_d = time.time()
for seq in range(300):
    for passo in range(6):
        fatta = rnd.choice(OPS)
        fatta()
        try:
            jr = w.build_job(show=False)
        except riuso.RiusoDiverso as exc:
            male.append((seq, passo, fatta.__name__, str(exc)[:200]))
            continue
        passi += 1
        if jr is None:
            continue
        diff = riuso.differenze(jr, da_zero())
        if diff:
            male.append((seq, passo, fatta.__name__, diff[:3]))
riusi_d, prep_d = w._riuso.riusi - riusi0, PREP[0] - prep0
print(f"      {passi} passi in {time.time() - t_d:.0f} s: {prep_d} preparazioni vere, {riusi_d} riusi")
check("D1 300 sequenze di modifiche a caso fatte di nascosto: a ogni passo il lavoro avuto è identico a quello "
      "preparato da zero", not male and passi == 1800, male[:3])
check("D2 nelle sequenze ci sono stati sia riusi sia preparazioni vere (almeno 300 e 300)", riusi_d >= 300
      and prep_d >= 300, (riusi_d, prep_d))
check("D3 nessuna differenza segnalata dal confronto in tutta la suite", not riuso.DIVERSI, riuso.DIVERSI[:2])
w.profile.invert_x = w.profile.invert_y = False
w.profile.slow_travel, w.profile.s_max, w.profile.bed_y, w.profile.job_start = False, 1000.0, 400.0, ""
lp.start_from.setCurrentIndex(lp.start_from.findData("absolute"))
lp.anchor.setValue(0)
lp.finish_origin.setChecked(True)
lp.optimize.setChecked(True)
for i_ in (1, 2, 3):
    cs_ = doc.layer(i_)
    cs_.mode, cs_.output, cs_.speed, cs_.passes, cs_.kerf = "line", True, 1500.0, 1, 0.0

# ============================================================================ X. guasti messi apposta
print("X. Guasti messi apposta")
vera_imp, vero_segnala, vero_prendi, vera_tieni = riuso.impronta, riuso.segnala_diverso, riuso.Memoria.prendi, \
    riuso.Memoria.tieni


def silenzioso(dove, diff):
    raise riuso.RiusoDiverso(dove)


def esito(fai_cambio, disfa_cambio, confronto=True):
    """Prepara, fa il cambiamento di nascosto, riprepara. -> «giusto» (lavoro uguale a quello da zero), «vecchio»
    (lavoro di prima: il guasto è passato), «fermato» (il confronto delle prove ha fermato il riuso sbagliato)."""
    os.environ["FLC_PROVA_RIUSO"] = "1" if confronto else "0"
    riuso.segnala_diverso = silenzioso
    try:
        w._riuso.butta()
        w.build_job(show=False)
        fai_cambio()
        try:
            j_ = w.build_job(show=False)
        except riuso.RiusoDiverso:
            return "fermato"
        return "giusto" if identico(j_) else "vecchio"
    finally:
        disfa_cambio()
        riuso.segnala_diverso = vero_segnala
        os.environ["FLC_PROVA_RIUSO"] = "1"
        w._riuso.butta()


def cambio_profilo():
    w.profile.invert_x = not w.profile.invert_x


def cambio_velocita():
    doc.layers[1].speed += 111.0


def disfa_velocita():
    doc.layers[1].speed -= 111.0


PROFILO_FERMO = copy.deepcopy(w.profile)
check("X0 senza guasti gli stessi scenari danno il lavoro giusto", esito(cambio_profilo, cambio_profilo) == "giusto"
      and esito(cambio_velocita, disfa_velocita) == "giusto")
riuso.impronta = lambda d, pr, o: vera_imp(d, PROFILO_FERMO, o)
x1, x1b = esito(cambio_profilo, cambio_profilo, False), esito(cambio_profilo, cambio_profilo, True)
riuso.impronta = vera_imp
check("X1 guasto «l'impronta non guarda il profilo»: C8 riceverebbe il lavoro vecchio, e il confronto delle prove "
      "lo ferma", x1 == "vecchio" and x1b == "fermato", (x1, x1b))
riuso.impronta = lambda d, pr, o: vera_imp(d, pr, dataclasses.replace(o, current_pos=(0.0, 0.0)))
lp.start_from.setCurrentIndex(lp.start_from.findData("current"))
w.canvas.set_head(100.0, 100.0)
x2 = esito(lambda: w.canvas.set_head(140.0, 100.0), lambda: w.canvas.set_head(100.0, 100.0), False)
x2b = esito(lambda: w.canvas.set_head(140.0, 100.0), lambda: w.canvas.set_head(100.0, 100.0), True)
riuso.impronta = vera_imp
lp.start_from.setCurrentIndex(lp.start_from.findData("absolute"))
check("X2 guasto «l'impronta non guarda dov'è la testa»: C10 se ne accorge, e il confronto lo ferma",
      x2 == "vecchio" and x2b == "fermato", (x2, x2b))
salta0 = riuso.SALTA
riuso.SALTA = salta0 | {"speed"}
x3, x3b = esito(cambio_velocita, disfa_velocita, False), esito(cambio_velocita, disfa_velocita, True)
riuso.SALTA = salta0 | {"hidden"}
f_x = doc.shapes[0]
x3c = esito(lambda: setattr(f_x, "hidden", not f_x.hidden), lambda: setattr(f_x, "hidden", not f_x.hidden), False)
riuso.SALTA = salta0
check("X3 guasto «un campo del livello (o di una forma) saltato dall'impronta»: C7 e C6d se ne accorgono",
      x3 == "vecchio" and x3b == "fermato" and x3c == "vecchio", (x3, x3b, x3c))
tv2 = TextShape("N {N}", "Arial", 8.0)
tv2.set_transform(spostata(40, 200))
doc.shapes.append(tv2)
serie0 = variables.STATE["serial"]


def imp_senza_variabili(d, pr, o):
    vero = variables.STATE["serial"]
    variables.STATE["serial"] = 1
    try:
        return vera_imp(d, pr, o)
    finally:
        variables.STATE["serial"] = vero


riuso.impronta = imp_senza_variabili
x4 = esito(lambda: variables.STATE.__setitem__("serial", serie0 + 3),
           lambda: variables.STATE.__setitem__("serial", serie0), False)
riuso.impronta = vera_imp
check("X4 guasto «l'impronta non guarda il numero di serie»: C11 se ne accorge", x4 == "vecchio", x4)
tv2.text = "Ore {ORA}"
orologio0 = riuso.OROLOGIO
riuso.OROLOGIO = __import__("re").compile(r"\{MAI\}")
w._riuso.butta()
w.build_job(show=False)
n_x5 = preparazioni(lambda: w.build_job(show=False))[0]
riuso.OROLOGIO = orologio0
w._riuso.butta()
check("X5 guasto «l'ora non riconosciuta»: C11b se ne accorge (il lavoro con l'ora verrebbe riusato)", n_x5 == 0, n_x5)
doc.shapes.remove(tv2)


def prendi_senza_copia(self, chiave):
    if chiave is None or chiave != self.chiave or self._lavoro is None:
        return None
    self.riusi += 1
    return self._lavoro, self._lavoro.preview, tuple(self._scarto)


riuso.Memoria.prendi = prendi_senza_copia
os.environ["FLC_PROVA_RIUSO"] = "0"
w._riuso.butta()
w.build_job(show=False)
jx = w.build_job(show=False)
try:
    jx.preview.shift(4.0, 4.0)
    jx.warnings.append("sporco")
    jy = w.build_job(show=False)
    x6 = identico(jy)
except Exception:  # noqa: BLE001
    x6 = False
riuso.Memoria.prendi = vero_prendi
os.environ["FLC_PROVA_RIUSO"] = "1"
w._riuso.butta()
check("X6 guasto «il lavoro tenuto da parte esce senza copia»: C19 se ne accorge", x6 is False)


def prendi_senza_chiave(self, chiave):
    return vero_prendi(self, self.chiave)


riuso.Memoria.prendi = prendi_senza_chiave
x7 = esito(cambio_velocita, disfa_velocita, False)
riuso.Memoria.prendi = vero_prendi
check("X7 guasto «l'impronta non viene confrontata»: ogni scenario riceverebbe il lavoro vecchio", x7 == "vecchio", x7)


def build_senza_ricontrollo():
    """Come build_job, ma tiene il lavoro senza ricalcolare l'impronta dopo la preparazione."""
    o = w.job_options()
    k_ = w._riuso.calcola(doc, w.profile, o)
    got = w._riuso.prendi(k_)
    if got is not None:
        return got[0]
    j_, pv_, off_ = w._generate_job(o)
    w._riuso.tieni(k_, j_, pv_, off_, j_.gen_ms)
    return j_


w._riuso.butta()
smax0 = w.profile.s_max
gcode.generate = _cambia_sotto
build_senza_ricontrollo()
gcode.generate = _vero_gen
w.profile.s_max = smax0  # il dato torna quello di prima: l'impronta è di nuovo quella con cui è stato messo via
jz = build_senza_ricontrollo()
x8 = identico(jz)
w._riuso.butta()
w.profile.s_max = smax0
gcode.generate = _cambia_sotto
w.build_job(show=False)
gcode.generate = _vero_gen
w.profile.s_max = smax0
x8b = identico(w.build_job(show=False))
w._riuso.butta()
check("X8 guasto «lavoro tenuto senza ricontrollare l'impronta dopo la preparazione»: il lavoro fatto con un dato "
      "cambiato a metà verrebbe riusato; con il ricontrollo (C18) no", x8 is False and x8b is True, (x8, x8b))
_vero_show = type(lp).show_job
visti = []
type(lp).show_job = lambda self, j_, pr_: visti.append(1)
w.build_job()
visti.clear()
w.build_job()
type(lp).show_job = _vero_show
check("X9 il riuso passa dalla stessa strada di una preparazione vera per riepilogo e anteprima (C20)", visti == [1])
cache_px = {}


def immagine_ricordata(self, im_):
    if id(im_) not in cache_px:
        sub = riuso._Impronta()
        vera_immagine(sub, im_)
        cache_px[id(im_)] = sub.h.digest()
    self.h.update(cache_px[id(im_)])


vera_immagine = riuso._Impronta._immagine
foto2 = Image.new("L", (60, 40), 90)
doc.images["f2"] = foto2
ish2 = ImageShape("f2", 30.0, 20.0, layer=0)
ish2.set_transform(spostata(200, 40))
doc.shapes.append(ish2)
doc.layer(0).mode = "image"
riuso._Impronta._immagine = immagine_ricordata
x10 = esito(lambda: foto2.paste(10, (0, 0, 30, 40)), lambda: foto2.paste(90, (0, 0, 60, 40)), False)
riuso._Impronta._immagine = vera_immagine
x10b = esito(lambda: foto2.paste(10, (0, 0, 30, 40)), lambda: foto2.paste(90, (0, 0, 60, 40)), False)
doc.shapes.remove(ish2)
doc.images.clear()
check("X10 guasto «pixel della foto ricordati invece che riletti»: una foto ritoccata sul posto darebbe il lavoro "
      "vecchio (C13)", x10 == "vecchio" and x10b == "giusto", (x10, x10b))
riuso.in_prova = lambda: False
riuso.impronta = lambda d, pr, o: vera_imp(d, PROFILO_FERMO, o)
x11 = esito(cambio_profilo, cambio_profilo, True)
riuso.impronta = vera_imp
riuso.in_prova = lambda: os.environ.get("FLC_PROVA_RIUSO") == "1"
check("X11 guasto «confronto delle prove spento»: il riuso sbagliato non verrebbe fermato (X1 se ne accorge)",
      x11 == "vecchio", x11)
check("X12 dopo i guasti tutto è tornato a posto: il lavoro è giusto e niente è rimasto segnalato",
      identico(w.build_job(show=False)) and not riuso.DIVERSI and riuso.impronta is vera_imp
      and riuso.Memoria.prendi is vero_prendi and riuso.SALTA == salta0)

w.editor.dirty = False
ok = sum(results)
print(f"\n[{UI}] {ok}/{len(results)} superati")
esci(0 if ok == len(results) else 1)
