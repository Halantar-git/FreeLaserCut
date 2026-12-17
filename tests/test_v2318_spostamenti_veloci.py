# FreeLaserCut — © 2026 fringuello79 — GPL-3.0-or-later
"""Versione 0.23.18 (rapporto 03E9, coda-0.23.17 J): consiglio al collegamento quando la scheda fa gli spostamenti a
vuoto molto più veloci del modello scelto nel catalogo.

Il dato: $110/$111 della scheda (mm/min) contro la velocità del modello nel catalogo (mm/min). Consiglio se la più alta
delle due è almeno 3 volte quella del catalogo e almeno 15 000 mm/min, con gli spostamenti lenti spenti.
Invarianti: solo un consiglio, niente cambia da solo; una volta per macchina e per valore della scheda («Ignora» vale
finché la scheda non cambia); mai sopra un altro avviso; mai con il simulatore o con un modello fuori catalogo.
Uso: python tests/test_v2318_spostamenti_veloci.py [classica|banco]
"""
import json
import os
import sys
import tempfile
import time
import types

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

from PySide6.QtWidgets import QApplication, QMessageBox  # noqa: E402

app = QApplication.instance() or QApplication([])
for _n in ("question", "information", "warning"):
    setattr(QMessageBox, _n, staticmethod(lambda *a, **k: QMessageBox.Yes))
from freelasercut import i18n, machines  # noqa: E402

i18n.set_language("it")
from freelasercut.grbl import SIM_PORT  # noqa: E402
from freelasercut.ui import main_window as mw  # noqa: E402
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


win = mw.MainWindow()
win.resize(1280, 800)
win.show()
spin(0.3)
vero_ctl = win.ctl
RATE = dict((c[0], c[5]) for c in machines.CATALOG)
MODELLO = "Atomstack A5 Pro"


def prova(x, y=None, model=MODELLO, port="COM9", slow=False, connected=True):
    win.profile.model, win.profile.slow_travel = model, slow
    s = {} if x is None else {110: str(x), 111: str(y if y is not None else x)}
    win.ctl = types.SimpleNamespace(connected=connected, port=port, board_settings=s, job_active=False, checking=False)
    try:
        return win.fast_travel()
    finally:
        win.ctl = vero_ctl


check("P0 il modello del rapporto è in catalogo a 10 000 mm/min", RATE.get(MODELLO) == 10000)
check("P1 il caso del rapporto (50 000 / 20 000 con un modello da 10 000): consiglio", prova(50000, 20000) == (50000.0, 10000.0))
check("P2 sotto 3 volte: niente", prova(29999) is None and prova(30000) == (30000.0, 10000.0))
lento = next(c for c in machines.CATALOG if c[5] <= 4000)
check(f"P3 sotto 15 000 mm/min niente, anche se 3 volte il catalogo ({lento[0]}, {lento[5]})",
      prova(14999, model=lento[0]) is None and prova(15000, model=lento[0]) is not None)
check("P4 spostamenti lenti già accesi: niente", prova(50000, slow=True) is None)
check("P5 simulatore, scollegata, modello fuori catalogo: niente", prova(50000, port=SIM_PORT) is None
      and prova(50000, connected=False) is None and prova(50000, model="Laser fatto in casa") is None)
check("P6 $110/$111 non letti o rovinati: niente", prova(None) is None and prova("x", "y") is None and prova(0, 0) is None
      and prova(float("nan")) is None)
check("P7 basta uno dei due assi", prova(5000, 45000) == (45000.0, 10000.0))
falsi = [(c[0], c[5]) for c in machines.CATALOG if c[5] and prova(c[5], model=c[0]) is not None]
check(f"P8 una scheda alla velocità del suo modello non dà mai il consiglio (tutti i {len(machines.CATALOG)} modelli)",
      not falsi, falsi[:5])


def mostra(x, y=None, slow=False):
    win.profile.model, win.profile.slow_travel = MODELLO, slow
    win.ctl = types.SimpleNamespace(connected=True, port="COM9", board_settings={110: str(x), 111: str(y or x)},
                                    job_active=False, checking=False)
    try:
        return win._check_fast_travel()
    finally:
        win.ctl = vero_ctl


win.banner.hide()
win.qs.remove("fast_travel_dismissed")
before = (win.profile.slow_travel, float(win.profile.travel_feed))
check("B1 il consiglio compare, una riga con i due numeri e due pulsanti", mostra(50000, 20000) and win.banner.isVisible()
      and "50000" in win.banner_text.text().replace(".", "").replace(" ", "") and "10000" in
      win.banner_text.text().replace(".", "").replace(" ", "") and win.banner_buttons.count() == 2, win.banner_text.text())
check("B2 comparire non cambia niente nel profilo", (win.profile.slow_travel, float(win.profile.travel_feed)) == before)
win.banner.hide()
mostra(50000, 20000)
ign = [win.banner_buttons.itemAt(i).widget() for i in range(win.banner_buttons.count())]
ign[1].click()
spin(0.05)
check("B3 «Ignora»: sparisce e non torna per la stessa scheda", not win.banner.isVisible() and not mostra(50000, 20000))
check("B4 la scheda cambia valore: torna", mostra(60000))
win.banner.hide()
win.show_banner("un altro avviso", "warn")
win.qs.remove("fast_travel_dismissed")
check("B5 mai sopra un altro avviso", not mostra(50000) and win.banner_text.text() == "un altro avviso")
win.banner.hide()
mostra(50000)
fix = [win.banner_buttons.itemAt(i).widget() for i in range(win.banner_buttons.count())][0]
win.ctl = types.SimpleNamespace(connected=True, port="COM9", board_settings={110: "50000"}, job_active=False, checking=False)
try:
    fix.click()
    spin(0.05)
finally:
    win.ctl = vero_ctl
check("B6 il pulsante accende gli spostamenti a vuoto più lenti (profilo e casella del pannello)",
      win.profile.slow_travel is True and win.laser.slow_travel.isChecked() and not win.banner.isVisible())
check("B7 e da quel momento niente consiglio", prova(50000, slow=win.profile.slow_travel) is None)
win.set_slow_travel(False)
frasi = ["La scheda fa gli spostamenti a vuoto fino a {0:g} mm/min; questo modello è dato per {1:g}. Se la testa perde la "
         "posizione (pezzi spostati o accavallati), accendi gli spostamenti a vuoto più lenti."]
for lang in [x for x in i18n.LANGUAGES if x != "it"]:
    cat = json.load(open(os.path.join(ROOT, "freelasercut", "locale", lang + ".json"), encoding="utf-8"))
    check(f"T1 {lang}: tradotto con i due numeri", all(cat.get(f) and "{0:g}" in cat[f] and "{1:g}" in cat[f] for f in frasi))
vero = mw.MainWindow.FAST_TRAVEL_RATIO
mw.MainWindow.FAST_TRAVEL_RATIO = 30.0
guasto = prova(50000, 20000) is None
mw.MainWindow.FAST_TRAVEL_RATIO = 0.5
guasto2 = bool(falsi) or bool([c for c in machines.CATALOG if c[5] and prova(c[5], model=c[0]) is not None])
mw.MainWindow.FAST_TRAVEL_RATIO = vero
check("F1 soglia troppo alta → P1 se ne accorge; troppo bassa → P8 se ne accorge", guasto and guasto2)
ok = sum(results)
print(f"\n[{UI}] {ok}/{len(results)} controlli superati")
esci(0 if ok == len(results) else 1)
