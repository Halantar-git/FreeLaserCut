# FreeLaserCut — © 2026 fringuello79 — GPL-3.0-or-later
"""Versione 0.23.18: esporta e importa la libreria dei materiali (coda-0.23.18-materiali-esporta.md).

Il dato: le voci dell'utente in materials.json (formato invariato) e, a richiesta, i materiali imparati (curve). Il file
di scambio ha tipo, versione e solo le voci dell'utente. Invarianti: andata e ritorno identico; una voce non valida non
entra mai (e si dice quale); un'importazione fallita lascia la libreria intatta; prima di scrivere c'è sempre una copia;
il formato di materials.json non cambia; niente va alla macchina.
A. Conti (core/materials): controllo delle voci, lettura dei file rovinati, unione, copia e ripristino.
B. Finestra vera (Classica e Banco): comandi nel menu e nella finestra, esporta, importa, doppioni, curve.
X. Guasti messi apposta.
Uso: python tests/test_v2318_materiali_esporta.py [classica|banco]
"""
import json
import math
import os
import sys
import tempfile

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
UI = "banco" if ("banco" in sys.argv or os.environ.get("FLC_UI") == "banco") else "classica"
os.environ["FLC_UI"] = UI
for _k in ("FLC_NO_DIALOGS", "FLC_NO_FIRST_RUN", "FLC_NO_UPDATE"):
    os.environ[_k] = "1"
_T = tempfile.mkdtemp()
for _k in ("APPDATA", "XDG_CONFIG_HOME"):
    os.environ[_k] = _T
os.environ["FLC_SETTINGS_INI"] = os.path.join(_T, "prova.ini")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tests"))

from PySide6.QtWidgets import QApplication  # noqa: E402

app = QApplication.instance() or QApplication([])
from freelasercut import i18n  # noqa: E402

i18n.set_language("it")
from freelasercut.core import burn_curve, materials as M  # noqa: E402
from freelasercut.ui import dialogs_materials as DM  # noqa: E402
from _uscita import esci  # noqa: E402

results = []


def check(name, cond, info=""):
    results.append(bool(cond))
    print(("  OK  " if cond else "  KO  ") + f"[{UI}] " + name, info if not cond else "", flush=True)


def mat(name, op="incisione", th=0.0, power=30.0, speed=1000.0, passes=1, **kw):
    return M.Material(name, op, th, power, speed, passes, **kw)


MIE = [mat("Tiglio", th=3, power=22.5, speed=2400.0), mat("Tiglio", "taglio", 3, 90, 300, 2, mode="line"),
       mat("Pelle conciata è", power=12, speed=6000, interval=0.08, note="lato fiore"),
       mat("Ardesia", power=60, speed=1500, defocus=1.5, mode="image", note="foto")]
f = os.path.join(_T, "lib" + M.LIB_EXT)


def scrivi(testo, nome="x"):
    p = os.path.join(_T, nome + M.LIB_EXT)
    with open(p, "w" if isinstance(testo, str) else "wb", **({"encoding": "utf-8"} if isinstance(testo, str) else {})) as fh:
        fh.write(testo)
    return p


# ===================================================================== A. conti
print("A. Conti")
txt = M.export_library_text(MIE)
d = json.loads(txt)
check("A1 file con tipo, versione, programma e solo le voci dell'utente", d["type"] == M.LIB_TYPE
      and d["version"] == M.LIB_VERSION and d["program"].startswith("FreeLaserCut") and len(d["materials"]) == 4
      and "curves" not in d)
r = M.read_library(txt, [])
check("A2 andata e ritorno identico, numeri e accenti compresi", not r["error"] and r["entries"] == MIE
      and not r["discarded"] and not r["duplicates"], r)
check("A2b anche dai byte con il segno BOM del Blocco note", M.read_library(("\ufeff" + txt).encode("utf-8"), [])["entries"]
      == MIE)
cattive = [{"name": ""}, {"name": "A", "power": 150}, {"name": "B", "power": float("nan")}, {"name": "C", "speed": 0},
           {"name": "D", "passes": 2.5}, {"name": "E", "passes": True}, {"name": "F", "power": "30"},
           {"name": "G", "operation": "fresatura"}, {"name": "H", "mode": "offset"}, {"name": "I" * 81},
           {"name": "J", "interval": 0.0}, {"name": "K", "defocus": -1}, {"name": "L", "thickness": 1e9},
           "non una voce", {"name": "M", "note": "x" * 401}, {"name": "N", "speed": -5}, {"name": 7},
           {"name": "O", "power": float("inf")}, {"name": "P", "source": 3}, {"name": "S senza operazione"}]
buone = [{"name": "Q", "operation": "taglio", "thickness": 4, "power": 100, "speed": 200, "passes": 3, "mode": "line",
          "campo_futuro": 1}, {"name": "R", "operation": "incisione"}]
cattive = [({"operation": "incisione", **c} if isinstance(c, dict) and "senza operazione" not in str(c.get("name"))
            and "operation" not in c else c) for c in cattive]
r = M.read_library(json.dumps({"type": M.LIB_TYPE, "version": 1, "materials": cattive + buone}, allow_nan=True), [])
check(f"A3 {len(cattive)} voci sbagliate (vuote, fuori limite, NaN, infinito, testo al posto di numeri, passate non "
      "intere, operazione o modalità sconosciute, nome o nota troppo lunghi) scartate dicendo il motivo; le buone "
      "entrano, campi sconosciuti ignorati e campi mancanti di serie", len(r["discarded"]) == len(cattive)
      and all(w for _, w in r["discarded"]) and [m.name for m in r["entries"]] == ["Q", "R"]
      and r["entries"][1] == M.Material("R", "incisione"), (len(r["discarded"]), [m.name for m in r["entries"]]))
rotti = {"vuoto": "", "non JSON": "ciao", "troncato": txt[: len(txt) // 2], "altro tipo": json.dumps(
    {"type": "freelasercut-macro", "version": 1, "materials": []}), "elenco": json.dumps(MIE and [1, 2]),
    "materiali non elenco": json.dumps({"type": M.LIB_TYPE, "version": 1, "materials": {}}),
    "versione strana": json.dumps({"type": M.LIB_TYPE, "version": "1", "materials": []}),
    "byte non UTF-8": b"\xff\xfe\x00rotto", "annidato": "[" * 100000 + "]" * 100000}
esiti = {k: M.read_library(v, MIE)["error"] for k, v in rotti.items()}
check("A4 file vuoto, non JSON, troncato, di un altro tipo, con struttura sbagliata, non UTF-8 o annidato all'infinito: "
      "solo un errore chiaro", all(esiti.values()), [k for k, v in esiti.items() if not v])
grosso = M.read_library(b"x" * (M.MAX_LIB_FILE + 1), [])
nuovo = M.read_library(json.dumps({"type": M.LIB_TYPE, "version": 99, "materials": []}), [])
check("A5 file troppo grande e file di una versione più nuova: errore che dice che cosa fare",
      "troppo grande" in grosso["error"] and "aggiorna" in nuovo["error"])
dop = M.read_library(M.export_library_text([MIE[0], mat("tiglio", th=3.001, power=50), MIE[1]]), [MIE[0]])
check("A6 doppioni: nel file (stesso nome senza maiuscole, operazione, spessore a 2 decimali) uno solo; con le mie "
      "segnalati", len(dop["entries"]) == 2 and len(dop["discarded"]) == 1 and dop["duplicates"] == [MIE[0].key()], dop)
fileM = [mat("Tiglio", th=3, power=50.0), mat("Faggio", power=40)]
add_mine = M.merge_library(MIE, fileM, "add", "mine")
add_theirs = M.merge_library(MIE, fileM, "add", "theirs")
rep = M.merge_library(MIE, fileM, "replace")
check("A7 aggiungi tenendo le mie, aggiungi usando quelle del file, sostituisci tutto",
      [m.name for m in add_mine] == ["Faggio", "Tiglio", "Tiglio", "Pelle conciata è", "Ardesia"]
      and add_mine[1].power == 22.5 and add_theirs[0].power == 50.0 and len(add_theirs) == 5
      and rep == fileM, ([m.name for m in add_mine], [m.power for m in add_theirs]))
tanti = [mat(f"m{i}") for i in range(M.MAX_USER + 50)]
check("A8 mai oltre il tetto di voci (al massimo {0})".format(M.MAX_USER),
      len(M.merge_library(MIE, tanti, "add")) == M.MAX_USER and len(M.merge_library([], tanti, "replace")) == M.MAX_USER
      and M.read_library(M.export_library_text(tanti), [])["over"] == 0)

M.save_user(MIE)
prima = open(M.user_path(), encoding="utf-8").read()
copia = M.backup_user()
copia2 = M.backup_user()
M.save_user([])
check("A9 copia della libreria: file nuovo ogni volta (mai sovrascritto), stesso contenuto", copia and copia2 and copia
      != copia2 and open(copia, encoding="utf-8").read() == prima and M.load_user() == [])
check("A10 ripristino dalla copia", M.restore_backup(copia) and M.load_user() == MIE)
check("A10b il formato di materials.json non cambia (elenco di voci come prima, leggibile dalle versioni vecchie)",
      isinstance(json.load(open(M.user_path(), encoding="utf-8")), list) and open(M.user_path(), encoding="utf-8").read()
      == json.dumps([__import__("dataclasses").asdict(m) for m in MIE], indent=1, ensure_ascii=False))

# ===================================================================== B. finestra
print("B. Finestra")
from freelasercut.ui import main_window as mw  # noqa: E402

w = mw.MainWindow()
w.show()
app.processEvents()
gruppo = w.m_laser_groups.get("Materiali")
voci = [a for a in gruppo.actions()] if gruppo else []
check("B1 i due comandi stanno in Laser → Materiali e hanno la scheda d'aiuto",
      w.acts["materials_export"] in voci and w.acts["materials_import"] in voci
      and all(k in __import__("freelasercut.ui.help_texts", fromlist=["x"]).HELP
              for k in ("materials_export", "materials_import")))
dlg = DM.MaterialLibraryDialog(None, w)
check("B2 nella finestra «Libreria materiali» ci sono «Esporta la libreria…» e «Importa una libreria…»",
      dlg.b_lib_export.text().startswith("Esporta") and dlg.b_lib_import.text().startswith("Importa"))
M.save_user(MIE)
msg = DM.export_library(dlg, f, with_curves=False)
check("B3 esporta: file scritto con le 4 voci, esito detto", os.path.exists(f) and "4 voci" in msg
      and M.read_library(open(f, encoding="utf-8").read(), [])["entries"] == MIE, msg)
M.save_user([])
msg = DM.import_library(dlg, f)
check("B4 importa in una libreria vuota: tutte le voci, nessuna domanda", M.load_user() == MIE and "Aggiunte 4" in msg, msg)
M.save_user([MIE[0]._replace(power=99.0) if hasattr(MIE[0], "_replace") else
             __import__("dataclasses").replace(MIE[0], power=99.0), mat("Faggio", power=40)])
msg = DM.import_library(dlg, f, mode="add", keep="mine")
lib = M.load_user()
check("B5 aggiungi tenendo le mie: il mio Tiglio a 99 % resta, le altre si aggiungono, copia fatta e detta",
      len(lib) == 5 and next(m for m in lib if m.key() == MIE[0].key()).power == 99.0
      and "salvata in «materials.prima-" in msg and os.path.exists(getattr(dlg, "_lib_backup", "")), msg)
msg = DM.import_library(dlg, f, mode="add", keep="theirs")
lib = M.load_user()
check("B6 aggiungi usando quelle del file: il Tiglio torna a 22,5 %, il Faggio resta",
      next(m for m in lib if m.key() == MIE[0].key()).power == 22.5 and any(m.name == "Faggio" for m in lib)
      and "Sostituite con quelle del file: 4" in msg, msg)
copia_b6 = dlg._lib_backup
msg = DM.import_library(dlg, f, mode="replace")
check("B7 sostituisci: solo le voci del file", M.load_user() == MIE and "sostituita" in msg, msg)
check("B7b la copia fatta prima di B7 rimette la libreria di B6", M.restore_backup(dlg._lib_backup)
      and len(M.load_user()) == 5 and copia_b6 != dlg._lib_backup)
M.save_user(MIE)
prima = open(M.user_path(), encoding="utf-8").read()
n_copie = len([x for x in os.listdir(os.path.dirname(M.user_path())) if x.startswith("materials.prima-")])
risposte = [DM.import_library(dlg, scrivi(v, "r" + str(i))) for i, v in enumerate(rotti.values())]
dopo_copie = len([x for x in os.listdir(os.path.dirname(M.user_path())) if x.startswith("materials.prima-")])
check("B8 file rovinati dalla finestra: la libreria resta identica, nessuna copia inutile, l'errore si dice",
      open(M.user_path(), encoding="utf-8").read() == prima and dopo_copie == n_copie and all(risposte), risposte[:2])
check("B9 file che non c'è: errore, libreria intatta", "Non riesco a leggere" in DM.import_library(
    dlg, os.path.join(_T, "manca" + M.LIB_EXT)) and open(M.user_path(), encoding="utf-8").read() == prima)
solo_cattive = scrivi(json.dumps({"type": M.LIB_TYPE, "version": 1, "materials": cattive[:3]}), "cattive")
msg = DM.import_library(dlg, solo_cattive)
check("B10 file con sole voci sbagliate: «nessuna voce valida» con i motivi, libreria intatta",
      "nessuna voce valida" in msg and "Scartate" in msg and open(M.user_path(), encoding="utf-8").read() == prima, msg)
# curve (materiali imparati)
check("B11 senza materiali imparati la domanda sulle curve non si fa e il file non le contiene",
      "curves" not in json.loads(open(f, encoding="utf-8").read()))
crv = burn_curve.BurnCurve(name="Tiglio imparato", photos=1, samples=[
    [0.2 * (k + 1), min(0.95, 0.04 + 0.1 * k), 1.0, 0.9, 0.85, 0.8, 10.0 + 9 * k, 3000.0] for k in range(10)])
crv.fit()
burn_curve.put(crv)
forma = list(burn_curve.get(crv.uid).ys)
fc = os.path.join(_T, "con-curve" + M.LIB_EXT)
msg = DM.export_library(dlg, fc, with_curves=True)
dentro = json.loads(open(fc, encoding="utf-8").read())
check("B12 esporta con i materiali imparati: il file li contiene e l'esito li conta",
      crv.ok and len(dentro.get("curves", [])) == 1 and "1 materiali imparati" in msg, msg)
burn_curve.remove(crv.uid)
msg = DM.import_library(dlg, fc, mode="add", keep="mine")
tornate = burn_curve.load_all()
check("B13 importa: la curva torna, con lo stesso nome e la stessa forma", len(tornate) == 1
      and tornate[0].name == "Tiglio imparato" and tornate[0].ys == forma and len(forma) >= 2 and "imparati aggiunti: 1" in msg, msg)
DM.import_library(dlg, fc, mode="add", keep="mine")
due = burn_curve.load_all()
check("B14 importata di nuovo: non sovrascrive quella che c'è (identificativo nuovo)", len(due) == 2
      and len({c.uid for c in due}) == 2)
dlg.close()

# ===================================================================== X. guasti messi apposta
print("X. Guasti messi apposta")
vero_check = M.check_entry
def senza_controllo(d_):
    if not isinstance(d_, dict):
        return None, "x"
    return M.Material(**{"operation": "incisione", **{k: v for k, v in d_.items()
                                                      if k in M.Material.__dataclass_fields__}}), ""


M.check_entry = senza_controllo
try:
    g1 = M.read_library(json.dumps({"type": M.LIB_TYPE, "version": 1, "materials": cattive[1:3]}, allow_nan=True), [])
finally:
    M.check_entry = vero_check
check("X1 guasto «voce non controllata»: entrerebbero potenze a 150 % e NaN (A3 se ne accorge)",
      len(g1["entries"]) == 2 and (g1["entries"][0].power == 150 or math.isnan(g1["entries"][1].power)))
vero_backup = M.backup_user
M.backup_user = lambda: ""
M.save_user(MIE)
dlg2 = DM.MaterialLibraryDialog(None, w)
msg = DM.import_library(dlg2, f, mode="replace")
M.backup_user = vero_backup
check("X2 guasto «importazione senza copia»: l'esito non dice dove sta la copia (B5 se ne accorge)",
      "salvata in" not in msg)
vero_read = M.read_library
M.read_library = lambda raw, have: {"error": None, "entries": [], "discarded": [], "duplicates": [], "curves": [],
                                    "over": 0}
M.save_user(MIE)
msg = DM.import_library(dlg2, scrivi("rotto", "g3"), mode="replace")
M.read_library = vero_read
check("X3 guasto «file rovinato letto come libreria vuota» (come load_user): con «sostituisci» la svuoterebbe; "
      "qui il «nessuna voce valida» la salva, e A4 controlla che il file rovinato dia un errore",
      M.load_user() == MIE and "nessuna voce valida" in msg, msg)
dlg2.close()
w.editor.dirty = False
ok = sum(results)
print(f"\n[{UI}] {ok}/{len(results)} superati")
esci(0 if ok == len(results) else 1)
