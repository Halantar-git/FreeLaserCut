# FreeLaserCut — © 2026 fringuello79 — GPL-3.0-or-later
"""Versione 0.23.17, punto H (JP, issue #41): esporta e importa le macro, per portarle su un altro computer.

File .flcmacros (JSON: tipo, versione 1, elenco nome + righe). All'importazione ogni macro passa dagli stessi controlli
di quando la si scrive; quelle sbagliate si scartano e si dice quali; nomi già presenti → «(2)»; mai oltre 12; le macro
arrivano nella finestra e si salvano solo con OK; niente va alla macchina.

E. andata e ritorno identica; F. file rovinati, troppo grandi, di un altro tipo, di una versione futura; N. nomi doppi
e lunghi; L. limite di 12; S. macro sbagliate scartate; R. macro con laser o impostazioni (avviso alla prima esecuzione
come oggi); O. salvate solo con OK, Annulla non salva; niente alla macchina; X. guasti messi apposta.
Uso: python tests/test_v2317_macro_esporta.py [classica|banco]
"""
import json
import os
import sys
import tempfile
import time

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
UI = "banco" if "banco" in sys.argv else "classica"
os.environ["FLC_UI"] = UI
os.environ["FLC_LANG"] = "it"
for _k in ("FLC_NO_DIALOGS", "FLC_NO_FIRST_RUN", "FLC_NO_UPDATE"):
    os.environ[_k] = "1"
_T = tempfile.mkdtemp()
for _k in ("APPDATA", "XDG_CONFIG_HOME", "HOME"):
    os.environ[_k] = _T
os.environ["FLC_SETTINGS_INI"] = os.path.join(_T, "prova.ini")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tests"))
from PySide6.QtWidgets import QApplication  # noqa: E402

app = QApplication.instance() or QApplication([])
from freelasercut import macros as M  # noqa: E402
from freelasercut.ui import macro_ui as MU  # noqa: E402

results = []


def check(name, cond, info=""):
    results.append(bool(cond))
    print(("  OK  " if cond else "  KO  ") + f"[{UI}] " + name, info if not cond else "", flush=True)


def spin(s):
    end = time.time() + s
    while time.time() < end:
        app.processEvents()
        time.sleep(0.005)


TRE = [{"name": "Aria", "code": "M8"}, {"name": "Parcheggio", "code": "G90\nG0 X0 Y0 ; a casa"},
       {"name": "Fuoco à", "code": "(sonda)\nG38.2 Z-20 F100\nG91 G0 Z2\nG90"}]


def file_(nome, contenuto):
    p = os.path.join(_T, nome)
    with open(p, "wb") as fh:
        fh.write(contenuto if isinstance(contenuto, bytes) else contenuto.encode("utf-8"))
    return p


# ================================================================== E. andata e ritorno
d = MU.MacroDialog(TRE)
path = d.export_to(os.path.join(_T, "mie"))
txt = open(path, encoding="utf-8").read()
data = json.loads(txt)
check("E1 esporta: file «mie.flcmacros», JSON leggibile con tipo, versione 1 e le 3 macro",
      path.endswith(".flcmacros") and data["type"] == "freelasercut-macros" and data["version"] == 1
      and data["macros"] == TRE and "\n" in txt, data)
e = MU.MacroDialog([])
msg = e.import_from(path)
check("E2 importa in un computer senza macro: identiche (nomi, righe, commenti, lettere accentate)",
      e.items == TRE and "Importate 3 macro" in msg and e.list.count() == 3, (e.items, msg))

# ================================================================== F. file sbagliati
casi = [("rotto.flcmacros", "{non è json", "rovinato"),
        ("vuoto.flcmacros", b"", "rovinato"),
        ("binario.flcmacros", b"\xff\xfe\x00\x81", "rovinato"),
        ("altro.flcmacros", json.dumps({"type": "freelasercut-profile", "version": 1, "macros": []}), "rovinato"),
        ("lista.flcmacros", json.dumps([1, 2]), "rovinato"),
        ("versione_testo.flcmacros", json.dumps({"type": M.FILE_TYPE, "version": "1", "macros": []}), "rovinato"),
        ("futuro.flcmacros", json.dumps({"type": M.FILE_TYPE, "version": 2, "macros": TRE}), "più nuova"),
        ("grande.flcmacros", json.dumps({"type": M.FILE_TYPE, "version": 1, "macros": TRE, "x": "a" * (300 * 1024)}),
         "troppo grande")]
esiti = []
for nome, cont, atteso in casi:
    g = MU.MacroDialog([{"name": "Mia", "code": "M8"}])
    m = g.import_from(file_(nome, cont))
    esiti.append((nome, atteso in m and g.items == [{"name": "Mia", "code": "M8"}], m))
check("F1 rovinato, vuoto, non testo, di un altro tipo, lista, versione scritta male, versione futura, oltre 256 kB: "
      "messaggio chiaro e niente cambia", all(x[1] for x in esiti), [x for x in esiti if not x[1]])

# ================================================================== N. nomi doppi e lunghi
lungo = "Accensione aria e parcheggio"  # più di 24 caratteri: tagliato a 24 come quando si scrive
f = file_("doppi.flcmacros", M.export_text([{"name": "Aria", "code": "M8"}, {"name": "aria", "code": "M9"},
                                            {"name": lungo, "code": "M8"}, {"name": lungo, "code": "M9"}]))
g = MU.MacroDialog([{"name": "Aria", "code": "M8"}])
g.import_from(f)
nomi = [m["name"] for m in g.items]
check("N1 nomi già presenti (anche maiuscole/minuscole): «Aria (2)», «aria (3)»; nomi lunghi entro 24 caratteri con il "
      "numero", nomi[:3] == ["Aria", "Aria (2)", "aria (3)"] and nomi[3] == lungo[:24]
      and nomi[4].endswith(" (2)") and len(nomi[4]) <= M.MAX_NAME and len(set(n.casefold() for n in nomi)) == 5, nomi)

# ================================================================== L. limite di 12
dieci = [{"name": f"M{i}", "code": "M8"} for i in range(10)]
cinque = file_("cinque.flcmacros", M.export_text([{"name": f"N{i}", "code": "M9"} for i in range(5)]))


def l1():
    h = MU.MacroDialog(list(dieci))
    m = h.import_from(cinque)
    return (len(h.items) == 12 and [x["name"] for x in h.items[10:]] == ["N0", "N1"] and "3 non entrano" in m
            and not h.b_new.isEnabled()), (len(h.items), m)


check("L1 10 macro + 5 dal file: ne entrano 2, «3 non entrano», «Nuova» spenta", *l1())


# ================================================================== S. macro sbagliate
def s1():
    bad = file_("sbagliate.flcmacros", json.dumps({"type": M.FILE_TYPE, "version": 1, "macros": [
        {"name": "Buona", "code": "M8"}, {"name": "Lunga", "code": "G1 X" + "1" * 200},
        {"name": "Strana", "code": "G0 X1\u0007"}, {"name": "Vuota", "code": "; solo un commento"},
        {"name": "", "code": "M8"}, {"name": "Numero", "code": 5}, "testo",
        {"name": "Troppe", "code": "\n".join(["G4 P0"] * 41)}]}))
    h = MU.MacroDialog([])
    m = h.import_from(bad)
    return ([x["name"] for x in h.items] == ["Buona"] and "Scartate" in m and "«Lunga»" in m and "«Strana»" in m
            and "«Vuota»" in m), ([x["name"] for x in h.items], m)


check("S1 macro con errori (riga troppo lunga, caratteri strani, nessun comando, senza nome, scritte male, troppe righe):"
      " scartate e nominate, la buona entra", *s1())

# ================================================================== R. laser e impostazioni
f = file_("rischi.flcmacros", M.export_text([{"name": "Puntino", "code": "M3 S10\nG4 P0.2"},
                                             {"name": "Reset", "code": "$RST=$"}]))
h = MU.MacroDialog([])
h.import_from(f)
rs = [M.risks(M.parse(x["code"])[0]) for x in h.items]
h.list.setCurrentRow(1)
h.list.setCurrentRow(0)
check("R1 macro che accendono il laser o cambiano la scheda entrano, e chiederanno conferma come quelle scritte a mano",
      rs == [{"laser"}, {"settings"}] and "chiederà conferma" in h.note.text(), (rs, h.note.text()))

# ================================================================== O. salvate solo con OK, niente alla macchina
from freelasercut.grbl import SIM_PORT  # noqa: E402
from freelasercut.ui.main_window import MainWindow  # noqa: E402

w = MainWindow()
w.show()
spin(0.3)
box = next(iter(w.findChildren(MU.MacroBox)), None)
qs = box.qs
M.save(qs, [{"name": "Mia", "code": "M8"}])
w.ctl.connect_port(SIM_PORT)
end = time.time() + 8
while time.time() < end and not w.ctl.board_settings.get(130):
    spin(0.05)
mandate = []
_sl = w.ctl.send_line
w.ctl.send_line = lambda line, *a, **k: (mandate.append(line), _sl(line, *a, **k))[1]


def o1():
    dlg = MU.MacroDialog(M.load(qs), box)
    dlg.import_from(path)
    prima = M.load(qs)
    dlg.reject()
    dopo_annulla = M.load(qs)
    dlg2 = MU.MacroDialog(M.load(qs), box)
    dlg2.import_from(path)
    salvate_prima_di_ok = M.load(qs)
    dlg2.accept()
    M.save(qs, dlg2.result_macros)
    finale = M.load(qs)
    ok = (prima == [{"name": "Mia", "code": "M8"}] and dopo_annulla == prima and salvate_prima_di_ok == prima
          and [x["name"] for x in finale] == ["Mia", "Aria", "Parcheggio", "Fuoco à"])
    M.save(qs, [{"name": "Mia", "code": "M8"}])
    return ok, (prima, dopo_annulla, finale)


spin(0.5)
mandate.clear()
check("O1 importate ma non salvate: Annulla non cambia niente; con OK si salvano", *o1())
spin(0.3)
check("O2 importare non manda niente alla macchina", not mandate, mandate)
box.reload()
check("O3 la scheda Movimento mostra i pulsanti come prima (una macro)", len(M.load(qs)) == 1)
w.ctl.send_line = _sl
w.ctl.disconnect_port()
spin(0.2)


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


_imp = MU.MacroDialog.import_from


def salva_subito(self, path=None):
    r = _imp(self, path)
    M.save(qs, self.items)
    return r


guasto("X1 guasto: l'importazione salva senza OK", lambda: setattr(MU.MacroDialog, "import_from", salva_subito),
       lambda: setattr(MU.MacroDialog, "import_from", _imp), o1)
_parse = M.parse
guasto("X2 guasto: all'importazione i controlli non si fanno",
       lambda: setattr(M, "parse", lambda code: ([str(code)], []) if isinstance(code, str) else ([], ["x"])),
       lambda: setattr(M, "parse", _parse), s1)
_max = M.MAX_MACROS
guasto("X3 guasto: limite di 12 ignorato all'importazione", lambda: setattr(M, "MAX_MACROS", 99),
       lambda: setattr(M, "MAX_MACROS", _max), l1)

print(f"{sum(results)}/{len(results)} superati", flush=True)
from _uscita import esci  # noqa: E402

esci(0 if all(results) else 1)
