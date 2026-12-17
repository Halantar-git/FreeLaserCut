"""0.23.18 — costi.json con due finestre di FLC aperte (avanzo A5 della 0.23.16).

Prima ogni finestra teneva in memoria il file letto all'apertura e lo riscriveva intero: la seconda che salvava
cancellava i prezzi e le macchine salvati dalla prima. Ora ogni modifica rilegge il file com'è adesso e ci aggiunge la
sua, come il contaore.

A. Due archivi sulla stessa cartella: materiali, macchine e generali dell'uno non cancellano quelli dell'altro.
B. Stessa voce cambiata da tutte e due: vince l'ultima (regola dichiarata), il resto resta.
C. aggiorna_da_file: rilegge solo se il file è cambiato; la finestra dei costi lo chiama quando si riapre.
D. Guasti voluti: file cancellato, file rovinato fra le due scritture (la copia di riserva buona non si perde),
   cartella non scrivibile, tanti materiali da due finestre (tetto rispettato), file con struttura sbagliata.
"""
import json
import os
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tests"))

from freelasercut import costi  # noqa: E402

results = []


def check(name, cond, info=""):
    results.append((name, bool(cond)))
    print(("OK   " if cond else "FAIL ") + name + ("" if cond else f"   [{info}]"))


def sul_file(d):
    with open(os.path.join(d, costi.FILE), encoding="utf-8") as fh:
        return json.load(fh)


# ============================================================ A. due finestre, voci diverse
D = tempfile.mkdtemp()
a, b = costi.Archivio(D), costi.Archivio(D)
a.ricorda_materiale("Compensato 3 mm", 18.5, "m2")
b.ricorda_materiale("Ardesia 20x20", 4.2, "foglio")
f = sul_file(D)
check("A1 materiale della prima finestra non cancellato dalla seconda",
      set(f["materiali"]) == {"Compensato 3 mm", "Ardesia 20x20"}, f["materiali"])
check("A2 la seconda finestra vede anche il materiale della prima", set(b.nomi_materiali()) ==
      {"Compensato 3 mm", "Ardesia 20x20"}, b.nomi_materiali())
a.set_macchina("Longer_B1", {"costo_orario": 2.5})
b.set_macchina("K40", {"costo_orario": 1.2})
f = sul_file(D)
check("A3 macchine salvate da finestre diverse restano tutte e due", set(f["macchine"]) == {"Longer_B1", "K40"}
      and abs(f["macchine"]["Longer_B1"]["costo_orario"] - 2.5) < 1e-9
      and abs(f["macchine"]["K40"]["costo_orario"] - 1.2) < 1e-9, f["macchine"])
a.set_generali({"iva": 10, "valuta": "CHF"})
f = sul_file(D)
check("A4 i generali della prima non cancellano macchine e materiali della seconda",
      f["generali"]["iva"] == 10 and set(f["macchine"]) == {"Longer_B1", "K40"}
      and set(f["materiali"]) == {"Compensato 3 mm", "Ardesia 20x20"}, f)
b.ricorda_materiale("Plexi 3 mm", 30, "m2")
f = sul_file(D)
check("A5 i materiali della seconda non riportano indietro i generali della prima",
      f["generali"]["iva"] == 10 and f["generali"]["valuta"] == "CHF" and "Plexi 3 mm" in f["materiali"], f)
check("A6 file ancora leggibile da una finestra nuova", costi.Archivio(D).nomi_materiali() ==
      ["Ardesia 20x20", "Compensato 3 mm", "Plexi 3 mm"])

# ============================================================ B. stessa voce
a.ricorda_materiale("Ardesia 20x20", 5.0, "foglio")
b.ricorda_materiale("Ardesia 20x20", 6.0, "foglio")
f = sul_file(D)
check("B1 stesso materiale da due finestre: vale l'ultimo prezzo", abs(f["materiali"]["Ardesia 20x20"]["prezzo"] - 6.0)
      < 1e-9 and len(f["materiali"]) == 3, f["materiali"])
b.set_macchina("Longer_B1", {"costo_orario": 3.0})
f = sul_file(D)
check("B2 stessa macchina: vale l'ultima, l'altra macchina resta", abs(f["macchine"]["Longer_B1"]["costo_orario"] - 3.0)
      < 1e-9 and "K40" in f["macchine"], f["macchine"])
n_bak = os.path.exists(os.path.join(D, costi.FILE + ".bak"))
check("B3 copia di riserva presente dopo le scritture", n_bak)

# ============================================================ C. aggiorna_da_file
D = tempfile.mkdtemp()
a, b = costi.Archivio(D), costi.Archivio(D)
check("C1 nessun file: niente da rileggere", a.aggiorna_da_file() is False)
a.ricorda_materiale("MDF 3 mm", 9, "m2")
check("C2 la finestra che ha scritto non rilegge per niente", a.aggiorna_da_file() is False)
check("C3 l'altra finestra non vede ancora il materiale (non ha riletto)", b.nomi_materiali() == [])
check("C4 l'altra rilegge perché il file è cambiato", b.aggiorna_da_file() is True and b.nomi_materiali() ==
      ["MDF 3 mm"], b.nomi_materiali())
check("C5 seconda chiamata senza cambi: non rilegge", b.aggiorna_da_file() is False)
src = open(os.path.join(ROOT, "freelasercut", "ui", "costi_ui.py"), encoding="utf-8").read()
i = src.index("def apri(win)")
check("C6 la finestra dei costi, riaperta, rilegge il file se è cambiato", "aggiorna_da_file()" in src[i:i + 900])

# ============================================================ D. guasti voluti
D = tempfile.mkdtemp()
a, b = costi.Archivio(D), costi.Archivio(D)
a.ricorda_materiale("Sughero", 12, "m2")
os.remove(os.path.join(D, costi.FILE))
b.ricorda_materiale("Cuoio", 40, "m2")
f = sul_file(D)
check("D1 file cancellato da fuori: si riscrive con quello che la finestra ha in memoria, senza errori",
      "Cuoio" in f["materiali"] and b.errore == "", f)

D = tempfile.mkdtemp()
a, b = costi.Archivio(D), costi.Archivio(D)
a.ricorda_materiale("Sughero", 12, "m2")
a.ricorda_materiale("Cuoio", 40, "m2")  # ora .bak = file buono con Sughero
with open(os.path.join(D, costi.FILE), "w", encoding="utf-8") as fh:
    fh.write("{rovinato")
b.ricorda_materiale("Feltro", 7, "m2")
bak = json.load(open(os.path.join(D, costi.FILE + ".bak"), encoding="utf-8"))
check("D2 file rovinato fra due scritture: messo da parte, la copia di riserva buona non viene coperta",
      "Sughero" in bak["materiali"] and any(".rovinato-" in x for x in os.listdir(D)), (bak, os.listdir(D)))
f = sul_file(D)
check("D3 dopo il file rovinato si scrive un file valido", "Feltro" in f["materiali"] and b.nota == "rovinato", f)

D = tempfile.mkdtemp()
with open(os.path.join(D, costi.FILE), "w", encoding="utf-8") as fh:
    json.dump(["non", "un", "dizionario"], fh)
a = costi.Archivio(D)
a.set_generali({"iva": 4})
check("D4 file con struttura sbagliata: nessun errore, si salva un file valido",
      sul_file(D)["generali"]["iva"] == 4 and a.errore == "")

D3 = os.path.join(tempfile.mkdtemp(), "file-non-cartella")
open(D3, "w").close()
c = costi.Archivio(D3)
check("D5 cartella non scrivibile: False e nota, nessuna eccezione", c.ricorda_materiale("X", 1, "m2") is False
      and c.errore != "" and c.aggiorna_da_file() is False)

D = tempfile.mkdtemp()
a, b = costi.Archivio(D), costi.Archivio(D)
for i in range(costi.MAX_MATERIALI // 2 + 30):
    a.ricorda_materiale(f"a{i}", i, "m2")
    b.ricorda_materiale(f"b{i}", i, "m2")
f = sul_file(D)
ultimo = costi.MAX_MATERIALI // 2 + 29
check("D6 tanti materiali da due finestre: tetto rispettato, restano i più recenti di tutte e due",
      len(f["materiali"]) == costi.MAX_MATERIALI and f"a{ultimo}" in f["materiali"] and f"b{ultimo}" in f["materiali"]
      and "a0" not in f["materiali"], len(f["materiali"]))

a = costi.Archivio(D)
prima = sul_file(D)
a.ricorda_materiale(f"b{ultimo}", ultimo, "m2")  # nessun cambio
check("D7 nessun cambio: il file non viene riscritto", sul_file(D) == prima)

# ============================================================ E. la prova si accorge del vecchio difetto
def con_guasto(attr, finto, prova):
    vero = getattr(costi.Archivio, attr)
    setattr(costi.Archivio, attr, finto)
    try:
        return prova()
    finally:
        setattr(costi.Archivio, attr, vero)


def scenario_a1():
    d = tempfile.mkdtemp()
    x, y = costi.Archivio(d), costi.Archivio(d)
    x.ricorda_materiale("P", 1, "m2")
    y.ricorda_materiale("Q", 2, "m2")
    return set(sul_file(d)["materiali"]) == {"P", "Q"}


def scenario_d2():
    d = tempfile.mkdtemp()
    x, y = costi.Archivio(d), costi.Archivio(d)
    x.ricorda_materiale("P", 1, "m2")
    x.ricorda_materiale("Q", 2, "m2")
    with open(os.path.join(d, costi.FILE), "w", encoding="utf-8") as fh:
        fh.write("{rovinato")
    y.ricorda_materiale("R", 3, "m2")
    return "P" in json.load(open(os.path.join(d, costi.FILE + ".bak"), encoding="utf-8")).get("materiali", {})


def rileggi_ingenuo(self):
    try:
        self.macchine, self.generali, self.materiali = self._carica(self.path)
    except Exception:  # noqa: BLE001
        pass


check("E1 guasto «non rilegge prima di scrivere»: A1 se ne accorge", scenario_a1() and
      not con_guasto("_rileggi", lambda self: None, scenario_a1))
try:
    e2 = con_guasto("_rileggi", rileggi_ingenuo, scenario_d2)
except Exception:  # noqa: BLE001
    e2 = False
check("E2 guasto «file rovinato copiato sulla riserva»: D2 se ne accorge", scenario_d2() and not e2)
check("E3 guasto «impronta mai aggiornata dopo il salvataggio»: C2 se ne accorge",
      not con_guasto("_segna", lambda self: None,
                     lambda: (lambda d: (lambda x: (x.ricorda_materiale("P", 1, "m2"), x.aggiorna_da_file() is False)[1])(
                         costi.Archivio(d)))(tempfile.mkdtemp())))

ok = sum(r for _, r in results)
print(f"\n{ok}/{len(results)} controlli superati")
sys.exit(0 if ok == len(results) else 1)
