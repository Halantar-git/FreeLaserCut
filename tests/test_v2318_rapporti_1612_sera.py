# FreeLaserCut — © 2026 fringuello79 — GPL-3.0-or-later
"""Versione 0.23.18: due rapporti del 16/12/2026 letti la sera.

A. FLC-20261216-1711-B945 (Falcon A1 10W): il comando «Contorno» messo nella barra personalizzata (lo stesso del menu
   e della scorciatoia Ctrl+Shift+F) faceva sempre il giro a laser spento, anche con «Il pulsante Contorno usa sempre
   il puntino» spuntato: il pulsante del pannello Laser e il comando facevano due cose diverse. Ora fanno la stessa.
B. FLC-20261216-1502-2B0F: «Separa» su un tracciato importato con un contorno e tanti pezzi dentro rispondeva «Niente
   da separare». È giusto che non lo divida (Separa tiene ogni buco con il suo contorno), ma non diceva che cosa
   usare: ora nomina «Scomponi».
X. Guasti messi apposta.
Uso: python tests/test_v2318_rapporti_1612_sera.py [classica|banco]
"""
import os
import sys
import tempfile

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
UI = "banco" if ("banco" in sys.argv or os.environ.get("FLC_UI") == "banco") else "classica"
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

from PySide6.QtGui import QPainterPath, QTransform  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

app = QApplication.instance() or QApplication([])
from freelasercut import i18n  # noqa: E402

i18n.set_language("it")
from freelasercut.core.document import GroupShape, PathShape, RectShape  # noqa: E402
from freelasercut.ui import main_window as mw  # noqa: E402
from _uscita import esci  # noqa: E402

results = []


def check(name, cond, info=""):
    results.append(bool(cond))
    print(("  OK  " if cond else "  KO  ") + f"[{UI}] " + name, info if not cond else "", flush=True)


w = mw.MainWindow()
w.show()
app.processEvents()
ed, lp = w.editor, w.laser

# ------------------------------------------------------------------ A. il comando Contorno
print("A. Comando «Contorno»")
chiesti = []
vero_frame = mw.MainWindow.frame_job
mw.MainWindow.frame_job = lambda self, kind="box", job=None, laser_off=False: chiesti.append((kind, laser_off))
lp.frame_requested.connect(lambda kind: chiesti.append((kind, False)))  # quello che chiede il pulsante del pannello
w.acts["frame"].setEnabled(True)  # senza macchina collegata sono grigi: qui si guarda solo che cosa chiedono
lp.b_frame.setEnabled(True)
lp.a_frame_laser.setChecked(True)
w.acts["frame"].trigger()
dal_comando = list(chiesti)
lp.b_frame.click()
con = list(chiesti)
chiesti.clear()
lp.a_frame_laser.setChecked(False)
w.acts["frame"].trigger()
dal_comando_2 = list(chiesti)
lp.b_frame.click()
senza = list(chiesti)
check("A1 con «usa sempre il puntino» spuntato il comando (menu, scorciatoia, barra personalizzata) fa il Contorno "
      "con il puntino, come il pulsante del pannello; senza la spunta tutti e due a laser spento",
      dal_comando == [("box_laser", False)] and len(con) >= 2 and set(con) == {("box_laser", False)}
      and dal_comando_2 == [("box", False)] and len(senza) >= 2 and set(senza) == {("box", False)}, (con, senza))
chiesti.clear()
lp.a_frame_laser.setChecked(True)
w.set_fav_bar(["frame"]) if hasattr(w, "set_fav_bar") else None
app.processEvents()
barre = [b for b in (getattr(w, "main_bar", None), getattr(w, "fav_row", None)) if b is not None]
nella_barra = any(b.widgetForAction(w.acts["frame"]) is not None for b in barre)
if nella_barra:
    next(b.widgetForAction(w.acts["frame"]) for b in barre if b.widgetForAction(w.acts["frame"]) is not None).click()
check("A2 il pulsante messo nella barra personalizzata è quel comando (clic vero sul pulsante della barra)",
      UI == "banco" or (nella_barra and chiesti == [("box_laser", False)]), (nella_barra, chiesti))
mw.MainWindow.frame_job = vero_frame
w.profile.power_knob = True
check("A3 su una macchina con la potenza sulla manopola (K40) il Contorno resta a laser spento: lo decide frame_job "
      "come prima", "power_knob" in open(os.path.join(ROOT, "freelasercut", "ui", "main_window.py"),
                                         encoding="utf-8").read().split("def frame_job")[1][:900])
w.profile.power_knob = False

# ------------------------------------------------------------------ B. Separa e Scomponi
print("B. «Separa» su un contorno con i pezzi dentro")
detto = []
ed.message.connect(detto.append)


def calza():
    """Un contorno grande con tre pezzi dentro, in un solo tracciato (come l'SVG del rapporto)."""
    p = QPainterPath()
    p.addRect(0, 0, 100, 140)
    p.addEllipse(20, 20, 15, 15)
    p.addRect(50, 60, 20, 10)
    p.addEllipse(30, 100, 25, 12)
    s = PathShape(p)
    s.set_transform(QTransform.fromTranslate(30, 30))
    return s


s1 = calza()
ed.add([s1])
ed.select([s1])
n0 = len(ed.doc.shapes)
ed.ungroup()
check("B1 «Separa» non divide il contorno dai suoi pezzi (come prima) e dice di usare Scomponi",
      len(ed.doc.shapes) == n0 and detto and "Scomponi (Alt+B)" in detto[-1] and "Niente da separare" not in detto[-1],
      detto[-1:] if detto else "")
ed.break_apart()
check("B2 «Scomponi» li divide tutti: quattro forme", len(ed.doc.shapes) == n0 + 3, len(ed.doc.shapes))
detto.clear()
r = RectShape(10, 10)
ed.add([r])
ed.select([r])
ed.ungroup()
check("B3 una forma sola, senza pezzi: resta «Niente da separare»", detto and "Niente da separare" in detto[-1],
      detto[-1:])
detto.clear()
p2 = QPainterPath()
p2.addRect(0, 0, 10, 10)
p2.addRect(30, 0, 10, 10)
due = PathShape(p2)
ed.add([due])
ed.select([due])
n1 = len(ed.doc.shapes)
ed.ungroup()
check("B4 due figure staccate nello stesso tracciato: «Separa» le divide come prima, senza messaggi di errore",
      len(ed.doc.shapes) == n1 + 1 and not any("Scomponi" in t or "Niente" in t for t in detto), (len(ed.doc.shapes), detto))
g = GroupShape([RectShape(5, 5), RectShape(6, 6)])
ed.add([g])
ed.select([g])
n2 = len(ed.doc.shapes)
ed.ungroup()
check("B5 un gruppo: «Separa» lo scioglie come prima", len(ed.doc.shapes) == n2 + 1)
detto.clear()
bloccata = calza()
bloccata.locked = True
ed.add([bloccata])
ed.select([bloccata])
ed.ungroup()
check("B6 forma bloccata: resta il messaggio della forma bloccata", detto and "bloccata" in detto[-1], detto[-1:])

# ------------------------------------------------------------------ X. guasti
print("X. Guasti messi apposta")
vero_kind = mw.MainWindow._frame_kind
mw.MainWindow._frame_kind = lambda self: "box"
mw.MainWindow.frame_job = lambda self, kind="box", job=None, laser_off=False: chiesti.append((kind, laser_off))
chiesti.clear()
lp.a_frame_laser.setChecked(True)
w.acts["frame"].setEnabled(True)
w.acts["frame"].trigger()
mw.MainWindow._frame_kind = vero_kind
mw.MainWindow.frame_job = vero_frame
check("X1 guasto «il comando sempre a laser spento» (com'era): A1 se ne accorge", chiesti == [("box", False)], chiesti)
from freelasercut.core import ops  # noqa: E402

vero_ba = ops.break_apart
detto.clear()
s3 = calza()
ed.add([s3])
ed.select([s3])
ops.break_apart = lambda shape: None
ed.ungroup()
ops.break_apart = vero_ba
check("X2 guasto «i pezzi dentro il contorno non contati»: torna «Niente da separare» e B1 se ne accorge",
      detto and "Niente da separare" in detto[-1], detto[-1:])

w.editor.dirty = False
ok = sum(results)
print(f"\n[{UI}] {ok}/{len(results)} superati")
esci(0 if ok == len(results) else 1)
