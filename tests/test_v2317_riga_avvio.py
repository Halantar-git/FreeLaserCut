# FreeLaserCut — © 2026 fringuello79 — GPL-3.0-or-later
"""Versione 0.23.17, punto K1 (rapporto FLC-20261213-2009-9A10: Banco chiuso dentro win.show(), tre schermi).

La riga «apertura della finestra» si scrive prima della guardia del Banco e dice l'interfaccia salvata. Ora, subito
prima di mostrare la finestra, una seconda riga dice: interfaccia usata davvero (anche il ripiego della guardia),
schermi con misure e scala, Officina sul secondo monitor, pannelli salvati ripristinati o no, Qt e piattaforma.
Niente dati personali.
Uso: python tests/test_v2317_riga_avvio.py [classica|banco]
"""
import getpass
import io
import os
import socket
import sys
import tempfile

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
UI = "banco" if "banco" in sys.argv else "classica"
os.environ["FLC_LANG"] = "it"
for _k in ("FLC_NO_DIALOGS", "FLC_NO_FIRST_RUN", "FLC_NO_UPDATE"):
    os.environ[_k] = "1"
os.environ.pop("FLC_UI", None)  # la scelta la fa la guardia, come all'avvio vero
_T = tempfile.mkdtemp()
for _k in ("APPDATA", "XDG_CONFIG_HOME", "HOME"):
    os.environ[_k] = _T
os.environ["FLC_SETTINGS_INI"] = os.path.join(_T, "prova.ini")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tests"))
from PySide6.QtWidgets import QApplication  # noqa: E402

app = QApplication.instance() or QApplication([])
from freelasercut import startup_guard as SG  # noqa: E402
from freelasercut.ui import banco as B  # noqa: E402
from freelasercut.ui.main_window import MainWindow  # noqa: E402

results = []


def check(name, cond, info=""):
    results.append(bool(cond))
    print(("  OK  " if cond else "  KO  ") + f"[{UI}] " + name, info if not cond else "", flush=True)


qs = B.settings()
B.save_mode(UI, qs)
qs.remove("win_state_v5")
w = MainWindow()
riga = SG.start_line(w)
check("K1 interfaccia usata davvero e nessun pannello salvato", f"interfaccia usata {UI}" in riga
      and "ripiego" not in riga and "pannelli salvati: nessuno" in riga, riga)
check("K2 schermi con numero, misure e scala; piattaforma; Qt e PySide6; sistema",
      "1 schermi: " in riga and "×" in riga and "@" in riga and "piattaforma offscreen" in riga and "Qt 6." in riga
      and "PySide6 6." in riga and f"sistema {sys.platform}" in riga, riga)
check("K3 Officina sul secondo monitor detta anche con un solo schermo",
      "Officina sul secondo monitor: sì, ma c'è un solo schermo" in riga or "Officina sul secondo monitor: no" in riga,
      riga)
stato = w.saveState(5)
w.close()
qs.setValue("win_state_v5", stato)
w2 = MainWindow()
r2 = SG.start_line(w2)
w2.close()
qs.setValue("win_state_v5", b"rovinato")
w3 = MainWindow()
r3 = SG.start_line(w3)
w3.close()
qs.remove("win_state_v5")
check("K4 pannelli salvati: ripristinati / non ripristinati (stato rovinato)",
      "pannelli salvati: ripristinati" in r2 and "pannelli salvati: non ripristinati" in r3, (r2, r3))
# ripiego della guardia: salvato Banco, ultimo avvio del Banco non riuscito -> Classica per questa volta
B.save_mode("banco", qs)
B._guard["forced"] = "classica"
try:
    w4 = MainWindow()
    r4 = SG.start_line(w4)
    w4.close()
finally:
    B._guard["forced"] = None
    B.save_mode(UI, qs)
check("K5 ripiego della guardia: dice «interfaccia usata classica (ripiego…)», non quella salvata",
      "interfaccia usata classica (ripiego" in r4, r4)
private = [x for x in {socket.gethostname(), getpass.getuser(), os.path.expanduser("~"), _T} if x and len(x) > 2]
check("K6 nessun dato personale: niente nome del PC, utente o percorsi", not any(p in r for p in private
                                                                                  for r in (riga, r2, r3, r4)),
      [p for p in private if any(p in r for r in (riga, r2, r3, r4))])
fake = io.StringIO()
old = SG._state["fault"]
SG._state["fault"] = fake
SG.note_start(w)
SG._state["fault"] = None
SG.note_start(w)
chiuso = io.StringIO()
chiuso.close()
SG._state["fault"] = chiuso
SG.note_start(w)
SG.note_start(None)
SG._state["fault"] = old
check("K7 la riga va nel registro dei crash; senza registro, chiuso o senza finestra: nessun errore",
      fake.getvalue().startswith("finestra aperta con: interfaccia usata") and fake.getvalue().endswith("\n"))
src = open(os.path.join(ROOT, "freelasercut", "ui", "main_window.py"), encoding="utf-8").read()
i_g, i_n, i_s = src.index("_banco.guard_start()"), src.index("startup_guard.note_start(win)"), \
    src.index("    win.show()\n    startup_guard.done()")
check("K8 nell'avvio: dopo la guardia del Banco e subito prima di win.show()", i_g < i_n < i_s
      and src[i_n:i_s].count("\n") <= 2, (i_g, i_n, i_s))  # 0.23.18: in mezzo c'è solo stage("mostra")


# guasto messo apposta: la riga legge la scelta salvata (come la riga di prima) invece di quella usata
def k5():
    B.save_mode("banco", qs)
    B._guard["forced"] = "classica"
    try:
        ww = MainWindow()
        r = SG.start_line(ww)
        ww.close()
    finally:
        B._guard["forced"] = None
        B.save_mode(UI, qs)
    return "interfaccia usata classica (ripiego" in r, r


_sl = SG.start_line
SG.start_line = lambda win=None: _sl(None).replace("interfaccia usata classica", "interfaccia usata " + str(
    qs.value("ui_mode")))
ok, info = k5()
check("X1 guasto: interfaccia salvata al posto di quella usata → la prova se ne accorge", not ok, info)
SG.start_line = _sl
check("X1: tolto il guasto la prova torna verde", k5()[0])

print(f"{sum(results)}/{len(results)} superati", flush=True)
from _uscita import esci  # noqa: E402

esci(0 if all(results) else 1)
