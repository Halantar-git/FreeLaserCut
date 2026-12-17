# FreeLaserCut — © 2026 fringuello79 — GPL-3.0-or-later
"""Versione 0.23.18 (rapporto C5A5, K40 con la scheda M2 Nano, interfaccia Banco): «Collega una K40 (scheda M2 Nano)…»
si trova anche nel Banco.

Controllato il 17/12: nel Banco la barra dei menu è nascosta e il comando (Laser → Configurazione della macchina) si
trovava solo con «Cerca un comando». Ora è anche nel tasto destro su «Connetti» (Classica: pannello Laser; Banco:
Officina → Laser), accanto a «Riconosci la macchina…» e alla velocità della porta.
K1 nel tasto destro su «Connetti».   K2 il pulsante si vede (Banco: aprendo l'Officina sulla linguetta Laser).
K3 «Cerca un comando» lo trova, con il percorso.   K4 azione visibile e attiva (non è sotto password).
F  guasto voluto: tolto dal tasto destro, K1 se ne accorge.
Uso: python tests/test_v2318_k40_banco.py [banco]
"""
import os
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
from PySide6.QtWidgets import QApplication, QMenu  # noqa: E402

app = QApplication([])
from freelasercut.ui.main_window import MainWindow  # noqa: E402
from _uscita import esci  # noqa: E402

UI = os.environ["FLC_UI"]
results = []


def check(name, cond, info=""):
    results.append(bool(cond))
    print(("  OK  " if cond else "  KO  ") + f"[{UI}] " + name + (f"  [{info}]" if info and not cond else ""), flush=True)


def spin(t=0.3):
    end = time.time() + t
    while time.time() < end:
        app.processEvents()
        time.sleep(0.01)


w = MainWindow()
w.resize(1500, 950)
w.show()
spin()
a = w.acts["k40_connect"]
menus = []
from freelasercut.ui import main_window as MW  # noqa: E402


class SpiaMenu(QMenu):
    def exec(self, *args, **kw):  # il menu non si apre davvero: si guarda che cosa contiene
        menus.append([x for x in self.actions() if not x.isSeparator()])
        return None


orig_menu = MW.QMenu
MW.QMenu = SpiaMenu


def nel_tasto_destro():
    menus.clear()
    w._connect_menu(w.btn_connect.rect().center())
    return bool(menus) and a in menus[-1]


check("K1 «Collega una K40 (scheda M2 Nano)…» nel tasto destro su «Connetti», con «Riconosci la macchina…»",
      nel_tasto_destro() and w.acts["identify"] in menus[-1], [x.text() for x in (menus[-1] if menus else [])])
if UI == "banco":
    check("K2 Banco: barra dei menu nascosta (per questo serve il tasto destro)", not w.menuBar().isVisible())
    w.banco.officina_show("laser")
    spin()
check("K2 il pulsante «Connetti» si vede" + (" aprendo l'Officina sulla linguetta Laser" if UI == "banco" else ""),
      w.btn_connect.isVisible())
from freelasercut.ui import banco as B  # noqa: E402

pal = B.CommandPalette(w)
pal.collect()
trovati = [p for x, p in pal.entries if x is a]
check("K3 «Cerca un comando» lo trova, con il percorso Laser › Configurazione della macchina",
      trovati and "Configurazione della macchina" in trovati[0], trovati)
check("K4 azione visibile e attiva (per tutti, non sotto password)", a.isVisible() and a.isEnabled())
orig_keys = w._connect_menu_keys
w._connect_menu_keys = lambda: ("identify", "serial_speed")
check("F1 guasto voluto: tolto dal tasto destro, K1 se ne accorge", not nel_tasto_destro())
w._connect_menu_keys = orig_keys
MW.QMenu = orig_menu
w.close()
ok = sum(results)
print(f"\n{ok}/{len(results)} superati")
esci(0 if ok == len(results) else 1)
