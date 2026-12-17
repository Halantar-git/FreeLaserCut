# FreeLaserCut — © 2026 fringuello79 — GPL-3.0-or-later
"""Versione 0.23.18 (Michele D., gruppo di Stefano Modena, 17/12): «nella libreria materiali, se sono già impostati
"taglio" e "incisione" su di un materiale, se voglio aggiungere per esempio "Riempimento" o "Immagine", sostituisce le
voci già presenti».

Causa: la voce si riconosceva da materiale, operazione e spessore; la modalità (linea, riempimento, immagine) non
contava, e «Salva come voce mia» con un'altra modalità sovrascriveva. Ora conta anche la modalità.
A  stesso materiale, operazione e spessore con tre modalità: tre voci tue; salvare di nuovo la stessa modalità
   sostituisce (non raddoppia).
B  nell'elenco: le tre righe si distinguono (« · Linea», « · Riempimento», « · Immagine»), una voce sola resta come prima;
   dopo il salvataggio è scelta la voce appena salvata; il titolo dice la modalità.
C  Elimina toglie solo quella scelta.
D  file vecchi: le voci salvate prima si leggono; tabelle dei produttori: una voce tua con un'altra modalità non nasconde
   più quella del produttore, con la stessa sì.
E  esporta/importa: una voce del file con un'altra modalità non è un doppione.
F  guasto voluto: chiave senza la modalità, la prova A se ne accorge.
Uso: python tests/test_v2318_materiali_modalita.py [banco]
"""
import json
import os
import sys
import tempfile
from dataclasses import replace

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
for _k in ("APPDATA", "XDG_CONFIG_HOME"):
    os.environ[_k] = tempfile.mkdtemp()
os.environ["FLC_SETTINGS_INI"] = os.path.join(tempfile.mkdtemp(), "prova.ini")
os.environ["FLC_UI"] = sys.argv[1] if len(sys.argv) > 1 else "classica"
os.environ["FLC_NO_DIALOGS"] = "1"
os.environ["FLC_NO_FIRST_RUN"] = "1"
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tests"))
from PySide6.QtWidgets import QApplication, QMessageBox  # noqa: E402

app = QApplication([])
QMessageBox.question = staticmethod(lambda *a, **k: QMessageBox.Yes)
QMessageBox.information = staticmethod(lambda *a, **k: QMessageBox.Ok)
QMessageBox.warning = staticmethod(lambda *a, **k: QMessageBox.Ok)

from freelasercut.core import materials as M  # noqa: E402
from freelasercut.ui import dialogs_materials as DM  # noqa: E402
from _uscita import esci  # noqa: E402

UI = os.environ["FLC_UI"]
results = []


def check(name, cond, info=""):
    results.append(bool(cond))
    print(("  OK  " if cond else "  KO  ") + f"[{UI}] " + name + (f"  [{info}]" if info and not cond else ""), flush=True)


M.save_user([])
dlg = DM.MaterialLibraryDialog(None, None)
dlg.show()
app.processEvents()


def compila(nome, op, th, mode, power, speed):
    dlg.e_name.setText(nome)
    dlg.e_op.setCurrentIndex(dlg.e_op.findData(op))
    dlg.e_th.setValue(th)
    dlg.e_mode.setCurrentIndex(dlg.e_mode.findData(mode))
    dlg.e_power.setValue(power)
    dlg.e_speed.setValue(speed)
    dlg.e_passes.setValue(1)


def righe(nome):
    """Le righe dell'elenco sotto il materiale (testo della prima colonna)."""
    for i in range(dlg.tree.topLevelItemCount()):
        g = dlg.tree.topLevelItem(i)
        if g.text(0).lower() == nome.lower():
            return [g.child(j).text(0) for j in range(g.childCount())]
    return []


def prova_a():
    """Ritorna (quante voci tue di pioppo dopo i tre salvataggi, dopo il quarto)."""
    M.save_user([])
    dlg.refresh()
    for mode, pw, sp in (("line", 50, 1500), ("fill", 40, 3000), ("image", 30, 6000)):
        compila("pioppo", "incisione", 3.0, mode, pw, sp)
        dlg._save()
    tre = len([m for m in M.load_user() if m.name == "pioppo"])
    compila("pioppo", "incisione", 3.0, "fill", 45, 3200)
    dlg._save()
    return tre, [m for m in M.load_user() if m.name == "pioppo"]


# ====================================================================== A
tre, dopo = prova_a()
check("A1 incisione 3 mm a linea, a riempimento e a immagine: tre voci tue, nessuna sostituita", tre == 3, tre)
fill = [m for m in dopo if m.mode == "fill"]
check("A2 salvando di nuovo a riempimento si sostituisce quella (ancora tre voci, valori nuovi)",
      len(dopo) == 3 and len(fill) == 1 and fill[0].power == 45 and fill[0].speed == 3200,
      [(m.mode, m.power) for m in dopo])
for op_, th_ in (("taglio", 3.0), ("taglio", 4.0)):
    compila("pioppo", op_, th_, "line", 60, 300)
    dlg._save()
check("A3 con taglio 3 mm e taglio 4 mm sono cinque voci, come nel caso di Michele più le due modalità",
      len([m for m in M.load_user() if m.name == "pioppo"]) == 5)

# ====================================================================== B
dlg.search.clear()
dlg.refresh()
r = righe("pioppo")
inc = [x for x in r if "Incisione 3 mm" in x]
check("B1 nell'elenco tre righe di «Incisione 3 mm», ognuna con la sua modalità",
      len(inc) == 3 and len(set(inc)) == 3 and any(x.endswith("· Linea") for x in inc)
      and any(x.endswith("· Riempimento") for x in inc) and any(x.endswith("· Immagine") for x in inc), r)
check("B2 le voci senza doppio restano scritte come prima («Taglio 3 mm», senza modalità)",
      any(x.endswith("Taglio 3 mm") for x in r) and any(x.endswith("Taglio 4 mm") for x in r), r)
compila("pioppo", "incisione", 3.0, "image", 31, 6100)
dlg._save()
cur = dlg._current()
check("B3 dopo il salvataggio è scelta la voce appena salvata (immagine)", cur is not None and cur.mode == "image"
      and cur.power == 31, cur)
check("B4 il titolo dice anche la modalità", dlg.title.text().endswith("· Immagine"), dlg.title.text())

# ====================================================================== C
dlg._delete()
rest = [m for m in M.load_user() if m.name == "pioppo"]
check("C1 Elimina toglie solo l'incisione a immagine", len(rest) == 4 and not any(m.mode == "image" for m in rest)
      and len([m for m in rest if m.operation == "incisione"]) == 2, [(m.operation, m.mode) for m in rest])

# ====================================================================== D
vecchio = [{"name": "noce", "operation": "incisione", "thickness": 3.0, "power": 20.0, "speed": 2000.0, "passes": 1,
            "defocus": 0.0, "mode": "fill", "interval": 0.1, "note": "", "source": "x", "machine": "x"},
           {"name": "noce", "operation": "taglio", "thickness": 3.0, "power": 80.0, "speed": 300.0, "passes": 2,
            "defocus": 0.0, "mode": "line", "interval": 0.1, "note": "", "source": "x", "machine": "x"},
           {"name": "faggio", "operation": "incisione", "thickness": 2.0, "power": 25.0, "speed": 2500.0, "passes": 1}]
with open(M.user_path(), "w", encoding="utf-8") as fh:
    json.dump(vecchio, fh)
u = M.load_user()
check("D1 un materials.json salvato prima (anche una voce senza «mode») si legge tutto", len(u) == 3
      and u[2].mode == "fill", [(m.name, m.mode) for m in u])
base = [m for m in M.builtin() if m.operation == "incisione"][0]
M.save_user([replace(base, mode="line" if base.mode != "line" else "fill", power=7.0)])
lib = M.library()
stesse = [m for m in lib if m.name == base.name and m.operation == base.operation and m.thickness == base.thickness]
check("D2 una voce tua con un'altra modalità non nasconde quella del produttore (ci sono tutte e due)",
      len(stesse) >= 2 and any(m.power == 7.0 for m in stesse) and any(m.mode == base.mode for m in stesse),
      [(m.mode, m.power) for m in stesse])
M.save_user([replace(base, power=7.0)])
stesse = [m for m in M.library() if m.key() == base.key()]
check("D3 con la stessa modalità la tua voce prende il posto di quella del produttore (come sempre)",
      len(stesse) == 1 and stesse[0].power == 7.0, [(m.mode, m.power) for m in stesse])

# ====================================================================== E
mie = [M.Material("pioppo", "incisione", 3.0, 50.0, 1500.0, 1, 0.0, "line")]
file_ = [M.Material("pioppo", "incisione", 3.0, 40.0, 3000.0, 1, 0.0, "fill"),
         M.Material("pioppo", "incisione", 3.0, 55.0, 1400.0, 1, 0.0, "line")]
res = M.read_library(M.export_library_text(file_), mie)
check("E1 importa: la voce a riempimento non è un doppione della tua a linea, quella a linea sì",
      res["error"] is None and len(res["entries"]) == 2 and res["duplicates"] == [mie[0].key()], res["duplicates"])
nuova = M.merge_library(mie, res["entries"], "add", "mine")
check("E2 aggiungendo tieni la tua a linea e in più la nuova a riempimento",
      len(nuova) == 2 and {(m.mode, m.power) for m in nuova} == {("line", 50.0), ("fill", 40.0)},
      [(m.mode, m.power) for m in nuova])

# ====================================================================== F guasto voluto
vera = M.Material.key
M.Material.key = lambda self: (self.name.lower(), self.operation, round(self.thickness, 2))
tre_g, _ = prova_a()
M.Material.key = vera
check("F1 guasto voluto (chiave senza la modalità, come prima): la prova A1 se ne accorge", tre_g != 3, tre_g)

dlg.close()
M.save_user([])
ok = sum(results)
print(f"\n{ok}/{len(results)} superati")
esci(0 if ok == len(results) else 1)
