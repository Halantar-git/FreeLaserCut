# FreeLaserCut — © 2026 fringuello79 — GPL-3.0-or-later
"""Versione 0.23.18: il livello ricorda il materiale (proposta dei costi 2.3, proposta dei valori per macchina punto 3).

Il dato: `CutSettings.material` = {"nome", "operazione", "spessore"} (spessore in mm), scritto da
`materials.apply_to_layer`. Non entra nel G-code. Nel file del progetto c'è solo se non è vuoto.
Strade che lo cambiano: applicare un materiale (finestra Materiali, collegamento con l'assistente), Annulla/Rifai,
apertura di un file (anche vecchio, rovinato o di una versione futura), copia dei livelli.
Invarianti: G-code identico con e senza materiale; progetto senza materiale salvato come prima (nessuna chiave in più);
«Usa questi livelli per i progetti nuovi» non porta il materiale nei progetti nuovi; il preventivo propone il materiale
solo se non ne ha già uno scelto e solo se i livelli che lavorano ne dicono uno solo; aprire i costi non segna il
progetto come modificato.

M. Il campo.   G. G-code.   P. Progetto su disco.   U. Annulla e livelli nuovi.   C. Preventivo.   F. Guasti.
Uso: python tests/test_v2318_livello_materiale.py [classica|banco]
"""
import json
import os
import sys
import tempfile
import time

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
UI = "banco" if "banco" in sys.argv else "classica"
os.environ["FLC_UI"] = UI
for _k in ("FLC_NO_DIALOGS", "FLC_NO_FIRST_RUN", "FLC_NO_UPDATE"):
    os.environ[_k] = "1"
_T = tempfile.mkdtemp()
os.environ["APPDATA"] = _T
os.environ["XDG_CONFIG_HOME"] = _T
os.environ["FLC_SETTINGS_INI"] = os.path.join(_T, "prova.ini")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tests"))

from PySide6.QtGui import QPainterPath  # noqa: E402
from PySide6.QtWidgets import QApplication, QMessageBox  # noqa: E402

app = QApplication.instance() or QApplication([])
for _n in ("question", "information", "warning"):
    setattr(QMessageBox, _n, staticmethod(lambda *a, **k: QMessageBox.Yes))
from freelasercut import costi, i18n  # noqa: E402

i18n.set_language("it")
from freelasercut.core import document, gcode, materials  # noqa: E402
from freelasercut.core.document import CutSettings, Document, PathShape  # noqa: E402
from freelasercut.profile import MachineProfile  # noqa: E402
from freelasercut.ui import costi_ui, main_window as mw  # noqa: E402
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


PIOPPO = materials.Material("Pioppo", "taglio", 3.0, power=100, speed=400, passes=2, mode="line")
INCIS = materials.Material("Pioppo", "incisione", 0.0, power=40, speed=3000, mode="fill", interval=0.1)
MDF = materials.Material("MDF", "taglio", 5.0, power=100, speed=200, passes=3, mode="line")

# ------------------------------------------------------------------ M. il campo
print("M. Il campo")
cs = CutSettings(index=1)
check("M1 di partenza vuoto, e nel dizionario del livello non c'è", cs.material == {} and "material" not in cs.to_dict()
      and cs.material_label() == "")
materials.apply_to_layer(PIOPPO, cs)
check("M2 applicato un materiale il livello lo ricorda", cs.material == {"nome": "Pioppo", "operazione": "taglio", "spessore": 3.0}
      and cs.material_label() == "Pioppo 3 mm", cs.material)
check("M3 andata e ritorno dal dizionario", CutSettings.from_dict(cs.to_dict()).material == cs.material
      and CutSettings.from_dict(cs.to_dict()) == cs)
materials.apply_to_layer(INCIS, cs)
check("M4 un altro materiale lo sostituisce; senza spessore l'etichetta non dice «0 mm»",
      cs.material == {"nome": "Pioppo", "operazione": "incisione", "spessore": 0.0} and cs.material_label() == "Pioppo")
BRUTTI = [None, 3, "Pioppo", [], {}, {"nome": ""}, {"nome": 5}, {"nome": "  "}, {"nome": "X", "spessore": "tre"},
          {"nome": "X", "spessore": float("nan")}, {"nome": "X", "spessore": -1}, {"nome": "X", "spessore": True},
          {"nome": "X" * 500, "operazione": 7, "spessore": 2.555, "futuro": 1}]
pul = [document.clean_material(b) for b in BRUTTI]
check("M5 valori rovinati o di una versione futura: puliti, mai un errore",
      (all(p == {} for p in pul[:8]) and pul[8] == {"nome": "X", "operazione": "", "spessore": 0.0}
          and pul[9]["spessore"] == 0.0 and pul[10]["spessore"] == 0.0 and pul[11]["spessore"] == 0.0
          and len(pul[12]["nome"]) == 80 and pul[12]["operazione"] == "" and pul[12]["spessore"] == 2.56
          and "futuro" not in pul[12]), pul)
d = CutSettings(index=2).to_dict()
d["material"] = {"nome": "Betulla", "operazione": "taglio", "spessore": 4}
check("M6 file con il materiale: letto", CutSettings.from_dict(d).material_label() == "Betulla 4 mm")
d["material"] = "rovinato"
check("M7 file con il materiale rovinato: vuoto, il resto del livello intatto", CutSettings.from_dict(d).material == {}
      and CutSettings.from_dict(d).index == 2)

# ------------------------------------------------------------------ G. G-code
print("G. Il G-code non cambia")


def lavoro(mat):
    doc = Document()
    q = QPainterPath()
    q.addRect(20, 20, 40, 30)
    doc.shapes.append(PathShape(q, layer=1))
    q2 = QPainterPath()
    q2.addEllipse(80, 20, 30, 30)
    doc.shapes.append(PathShape(q2, layer=2))
    for i, m in ((1, PIOPPO), (2, INCIS)):
        materials.apply_to_layer(m, doc.layer(i))
        if not mat:
            doc.layer(i).material = {}
    return gcode.generate(doc, MachineProfile(), gcode.JobOptions()).lines


check("G1 stesso G-code, riga per riga, con e senza il materiale nei livelli", lavoro(True) == lavoro(False)
      and len(lavoro(True)) > 20)

# ------------------------------------------------------------------ P. progetto su disco
print("P. Il progetto su disco")


def salva_e_leggi(doc):
    p = os.path.join(tempfile.mkdtemp(), "prova.flcut")
    doc.save(p)
    return p, Document.load(p)


def progetto(p):
    """Il testo del progetto dentro il file (il .flcut è uno zip con project.json)."""
    import zipfile

    with zipfile.ZipFile(p) as z:
        return z.read("project.json").decode("utf-8")


doc = Document()
q = QPainterPath()
q.addRect(10, 10, 20, 20)
doc.shapes.append(PathShape(q, layer=1))
doc.layer(1)
p0, d0 = salva_e_leggi(doc)
testo0 = progetto(p0)
check("P1 progetto senza materiale: nel file non c'è la parola «material»", '"material"' not in testo0 and '"layers"' in testo0)
materials.apply_to_layer(MDF, doc.layer(1))
p1, d1 = salva_e_leggi(doc)
check("P2 progetto con il materiale: riaperto lo ricorda", d1.layer(1).material_label() == "MDF 5 mm")
p2, d2 = salva_e_leggi(d1)
check("P3 riaperto e risalvato: progetto identico", progetto(p1) == progetto(p2) and '"material"' in progetto(p1))
con = json.loads(progetto(p1))
doc.layer(1).material = {}
p3, _ = salva_e_leggi(doc)
senza = json.loads(progetto(p3))
for lay in (con.get("layers") or {}).values() if isinstance(con.get("layers"), dict) else con.get("layers", []):
    if isinstance(lay, dict):
        lay.pop("material", None)
check("P4 tolto il materiale, il progetto è identico a quello con il materiale meno quella sola voce", con == senza)

# ------------------------------------------------------------------ U. annulla e livelli dei progetti nuovi
print("U. Annulla e livelli dei progetti nuovi")
win = mw.MainWindow()
win.resize(1280, 800)
win.show()
spin(0.3)
ed = win.editor
ed.add([PathShape(QPainterPath(q), layer=1)], "p")
cs1 = ed.doc.layer(1)
ed.run("Materiale", materials.apply_to_layer, PIOPPO, cs1)
check("U1 applicato dalla finestra principale: il livello lo ricorda", ed.doc.layer(1).material_label() == "Pioppo 3 mm")
ed.undo()
spin(0.05)
check("U2 Annulla lo toglie insieme a velocità e potenza", ed.doc.layer(1).material == {}
      and ed.doc.layer(1).speed != PIOPPO.speed)
ed.redo()
spin(0.05)
check("U3 Rifai lo rimette", ed.doc.layer(1).material_label() == "Pioppo 3 mm")
rem = win._layers_to_remember()
check("U4 «Usa questi livelli per i progetti nuovi»: niente materiale", 1 in rem and "material" not in rem[1])
cs_only = ed.doc.layer(5)
cs_only.material = {"nome": "Sughero", "operazione": "taglio", "spessore": 2.0}
check("U5 un livello di fabbrica che ha solo il materiale non viene ricordato", 5 not in win._layers_to_remember())
cs_only.material = {}

# ------------------------------------------------------------------ C. preventivo
print("C. Il materiale proposto nel preventivo")


def L(i, mode, mat=None, out=True):
    c = CutSettings(index=i, mode=mode, output=out)
    if mat:
        materials.apply_to_layer(mat, c)
        c.mode, c.output = mode, out
    return c


check("C1 un livello di taglio con il materiale: proposto", costi.materiale_dai_livelli([L(1, "line", PIOPPO)]) == "Pioppo 3 mm")
check("C2 taglio e incisione con materiali diversi: vale quello del taglio",
      costi.materiale_dai_livelli([L(1, "fill", INCIS), L(2, "line", MDF)]) == "MDF 5 mm")
check("C3 due tagli con materiali diversi: nessuna proposta",
      costi.materiale_dai_livelli([L(1, "line", PIOPPO), L(2, "line", MDF)]) == "")
check("C4 due tagli, uno solo sa il materiale: quello",
      costi.materiale_dai_livelli([L(1, "line", PIOPPO), L(2, "line")]) == "Pioppo 3 mm")
check("C5 nessun taglio con il materiale: vale l'incisione", costi.materiale_dai_livelli([L(1, "fill", INCIS), L(2, "line")]) == "Pioppo")
check("C6 livello spento: non conta", costi.materiale_dai_livelli([L(1, "line", MDF, out=False), L(2, "line", PIOPPO)]) == "Pioppo 3 mm")
check("C7 nessun livello o nessun materiale: niente", costi.materiale_dai_livelli([]) == ""
      and costi.materiale_dai_livelli([L(1, "line")]) == "")

ed.doc.shapes.clear()
ed.add([PathShape(QPainterPath(q), layer=7)], "p")
ed.run("Materiale", materials.apply_to_layer, MDF, ed.doc.layer(7))
ed.doc.layer(7).mode = "line"
ed.doc.preventivo = {}
win.costi = costi.Archivio(tempfile.mkdtemp())
win.costi.ricorda_materiale("MDF 5 mm", 12.5, "m2")
ed.dirty = False
dlg = costi_ui.apri(win)
spin(0.3)
check("C8 finestra dei costi: materiale proposto dal livello, con il prezzo già ricordato",
      dlg.mat.currentText() == "MDF 5 mm" and abs(dlg.prezzo.value() - 12.5) < 1e-9 and dlg.mat_suggerito == "MDF 5 mm",
      (dlg.mat.currentText(), dlg.prezzo.value()))
check("C9 aprire i costi non segna il progetto come modificato", ed.dirty is False)
dlg.close()
spin(0.2)
ed.doc.preventivo = costi.pulisci_preventivo({"materiale": "Plexiglas 3 mm", "prezzo_materiale": 30.0})
dlg = costi_ui.apri(win)
spin(0.3)
check("C10 materiale già scelto nel preventivo: resta quello", dlg.mat.currentText() == "Plexiglas 3 mm"
      and abs(dlg.prezzo.value() - 30.0) < 1e-9 and dlg.mat_suggerito == "")
dlg.close()
spin(0.2)

# ------------------------------------------------------------------ F. guasti
print("F. Guasti messi apposta")


def con_guasto(obj, nome, finto, prova):
    vero = getattr(obj, nome)
    setattr(obj, nome, finto)
    try:
        try:
            return prova()
        except Exception:
            return False
    finally:
        setattr(obj, nome, vero)


def p1():
    d = Document()
    d.shapes.append(PathShape(QPainterPath(q), layer=1))
    d.layer(1)
    pth, _ = salva_e_leggi(d)
    return '"material"' not in progetto(pth)


def m2():
    c = CutSettings(index=1)
    materials.apply_to_layer(PIOPPO, c)
    return c.material_label() == "Pioppo 3 mm"


def c3():
    return costi.materiale_dai_livelli([L(1, "line", PIOPPO), L(2, "line", MDF)]) == ""


from dataclasses import asdict  # noqa: E402

vero_apply = materials.apply_to_layer


def apply_senza(m, c):
    vero_apply(m, c)
    c.material = {}


check("F0 senza guasti P1, M2 e C3 passano", p1() and m2() and c3())
check("F1 materiale sempre scritto nel file → P1 se ne accorge", not con_guasto(CutSettings, "to_dict", lambda self: asdict(self), p1))
check("F2 apply che non lo ricorda → M2 se ne accorge", not con_guasto(materials, "apply_to_layer", apply_senza, m2))
check("F3 proposta del primo materiale trovato anche se sono diversi → C3 se ne accorge",
      not con_guasto(costi, "materiale_dai_livelli",
                     lambda layers: next((c.material_label() for c in layers if c.material_label()), ""), c3))

ok = sum(results)
print(f"\n[{UI}] {ok}/{len(results)} controlli superati")
esci(0 if ok == len(results) else 1)
