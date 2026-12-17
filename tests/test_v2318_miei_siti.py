# FreeLaserCut — © 2026 fringuello79 — GPL-3.0-or-later
"""Versione 0.23.18: «I miei siti» (proposta di universalecinema-boop, issue #42; approvata da Ale il 15/12/2026).

Il dato: un elenco di siti (nome ≤ 60, indirizzo solo https://, gruppo facoltativo, al massimo 60) nelle impostazioni
del programma. Invarianti: si apre solo il browser di sistema; indirizzi non https rifiutati con il motivo, anche da un
file; la cartella dei download si guarda solo dopo un clic e per un tempo limitato; si propongono solo file nuovi,
completi e importabili; niente si importa senza clic; l'elenco non va nei rapporti.
A. Indirizzi e voci. B. File di scambio. C. Sorveglianza dei download (orologio finto). D. Finestra, menu, fascia
(Classica e Banco). X. Guasti messi apposta.
Uso: python tests/test_v2318_miei_siti.py [classica|banco]
"""
import json
import os
import sys
import tempfile
import time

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
from freelasercut import miei_siti as S  # noqa: E402
from _uscita import esci  # noqa: E402

results = []


def check(name, cond, info=""):
    results.append(bool(cond))
    print(("  OK  " if cond else "  KO  ") + f"[{UI}] " + name, info if not cond else "", flush=True)


def spin(t=0.05):
    end = time.time() + t
    while time.time() < end:
        app.processEvents()
        time.sleep(0.005)


# ===================================================================== A. indirizzi
print("A. Indirizzi")
buoni = {"https://www.festi.info/boxes.py/": "https://www.festi.info/boxes.py/",
         "  https://esempio.it/a?b=1#c ": "https://esempio.it/a?b=1#c", "boxes.py": "https://boxes.py",
         "HTTPS://Esempio.IT": "HTTPS://Esempio.IT", "https://xn--caf-dma.fr/": "https://xn--caf-dma.fr/",
         "https://esempio.it:8443/x": "https://esempio.it:8443/x"}
check("A1 indirizzi buoni accettati (anche senza https:// davanti, con porta, maiuscole, nomi internazionali)",
      all(S.controlla_url(k) == (v, "") for k, v in buoni.items()), {k: S.controlla_url(k) for k in buoni})
cattivi = ["http://esempio.it", "ftp://esempio.it", "file:///C:/Windows", "javascript:alert(1)",
           "data:text/html,<b>x</b>", "mailto:a@b.it", "https://esempio .it", "https://localhost", "https://",
           "https://.it", "https://esempio.", "https://a..b", "https://utente:password@esempio.it",
           "https://esempio.it:99999", "https://" + "a" * 2000 + ".it", "", "   ", None, 42, "https://esempio.it/\x00",
           "https://esempio.it/\nx", "smb://server/cartella", "chrome://settings"]
rifiutati = [S.controlla_url(c) for c in cattivi]
check(f"A2 {len(cattivi)} indirizzi rifiutati con il motivo (http, ftp, file, javascript, data, mailto, spazi, senza "
      "punto, vuoti, nome e password, porta sbagliata, troppo lunghi, caratteri di controllo)",
      all(u == "" and why for u, why in rifiutati), [c for c, r in zip(cattivi, rifiutati) if r[0]])
check("A3 il motivo di un http:// dice che si aprono solo indirizzi https://", "https" in S.controlla_url(
    "http://esempio.it")[1])
v, why = S.pulisci({"name": "  Scatole   con   cerniera ", "url": "festi.info/boxes.py", "group": " Scatole "})
check("A4 voce pulita: spazi del nome e del gruppo sistemati, https:// aggiunto", v == {
    "name": "Scatole con cerniera", "url": "https://festi.info/boxes.py", "group": "Scatole"} and not why, v)
check("A5 voci sbagliate: senza nome, nome lungo, gruppo non testo, non un dizionario",
      all(S.pulisci(x)[0] is None for x in ({"url": "https://a.it"}, {"name": "x" * 61, "url": "https://a.it"},
                                             {"name": "a", "url": "https://a.it", "group": 3}, "testo", None)))

# ===================================================================== B. file di scambio
print("B. File")
SITI = [{"name": "Scatole", "url": "https://festi.info/boxes.py/", "group": "Scatole"},
        {"name": "Caratteri è", "url": "https://fonts.esempio.org/", "group": ""},
        {"name": "Immagini", "url": "https://img.esempio.com/x?y=1", "group": "Foto"}]
t = S.esporta_testo(SITI)
r = S.importa(t, [])
check("B1 andata e ritorno identico (accenti, parametri, gruppi)", r["added"] == SITI and not r["discarded"]
      and json.loads(t)["type"] == S.FILE_TYPE)
r2 = S.importa(t, SITI[:1])
check("B2 doppioni (stesso indirizzo, maiuscole comprese) contati e non aggiunti", len(r2["added"]) == 2
      and r2["doppi"] == 1)
mista = json.dumps({"type": S.FILE_TYPE, "version": 1, "sites": SITI + [
    {"name": "Cattivo", "url": "http://x.it"}, {"name": "JS", "url": "javascript:alert(1)"}, {"name": ""}, 5]})
r3 = S.importa(mista, [])
check("B3 da un file: indirizzi non https e voci sbagliate scartati dicendo il motivo", len(r3["added"]) == 3
      and len(r3["discarded"]) == 4 and all(w for _, w in r3["discarded"]), r3["discarded"])
rotti = ["", "ciao", t[:20], json.dumps({"type": "freelasercut-macro", "version": 1, "sites": []}),
         json.dumps({"type": S.FILE_TYPE, "version": "1", "sites": []}), b"\xff\xfe", b"x" * (S.MAX_FILE + 1),
         "[" * 50000 + "]" * 50000, json.dumps({"type": S.FILE_TYPE, "version": 1, "sites": {}})]
check("B4 file rovinati, troncati, di un altro tipo, enormi o annidati: solo un errore",
      all(S.importa(x, [])["error"] for x in rotti) and "aggiorna" in S.importa(
          json.dumps({"type": S.FILE_TYPE, "version": 9, "sites": []}), [])["error"])
molti = [{"name": f"s{i}", "url": f"https://s{i}.esempio.it"} for i in range(S.MAX_SITI + 10)]
r4 = S.importa(json.dumps({"type": S.FILE_TYPE, "version": 1, "sites": molti}), SITI)
check("B5 mai oltre il tetto di siti", len(r4["added"]) == S.MAX_SITI - len(SITI) and r4["over"] == 13)
check("B6 gruppi: prima quelli senza gruppo, poi nell'ordine in cui compaiono",
      [g for g, _ in S.gruppi(SITI)] == ["", "Scatole", "Foto"])

# ===================================================================== C. sorveglianza
print("C. Download")
DL = tempfile.mkdtemp()
ora = [1000.0]
vecchio = os.path.join(DL, "vecchio.svg")
open(vecchio, "w").write("<svg/>")
os.utime(vecchio, (900.0, 900.0))
sv = S.Sorveglia(DL, minuti=15, orologio=lambda: ora[0])


def nuovo(nome, testo="x" * 50, quando=None):
    p = os.path.join(DL, nome)
    with open(p, "w") as fh:
        fh.write(testo)
    t_ = ora[0] if quando is None else quando
    os.utime(p, (t_, t_))
    return p


check("C1 al clic: niente da proporre, e il file che c'era già non si proporrà mai", sv.attiva and sv.passo() == [])
ora[0] += 2
p1 = nuovo("scatola.svg")
uno = sv.passo()
ora[0] += 2
due = sv.passo()
ora[0] += 2
tre = sv.passo()
check("C2 file nuovo: si propone quando la sua misura è ferma per un passo, una volta sola", uno == [] and due == [p1]
      and tre == [], (uno, due, tre))
ora[0] += 2
pp = nuovo("foto.png.crdownload")
pp2 = nuovo("disegno.dxf.part")
sv.passo()
ora[0] += 2
check("C3 download non finiti (.crdownload, .part) ignorati", sv.passo() == [])
os.replace(pp, os.path.join(DL, "foto.png"))
os.utime(os.path.join(DL, "foto.png"), (ora[0], ora[0]))
sv.passo()
ora[0] += 2
check("C3b finito e rinominato: si propone", sv.passo() == [os.path.join(DL, "foto.png")])
nuovo("leggimi.txt")
nuovo("programma.exe")
nuovo("archivio.zip")
nuovo(".nascosto.svg")
sv.passo()
ora[0] += 2
check("C4 file che FreeLaserCut non sa importare (txt, exe, zip, nascosti) ignorati", sv.passo() == [])
cresce = nuovo("grande.jpg", "a")
sv.passo()
ora[0] += 2
with open(cresce, "a") as fh:
    fh.write("b" * 100)
os.utime(cresce, (ora[0], ora[0]))
mezzo = sv.passo()
ora[0] += 2
fine = sv.passo()
check("C5 file che sta ancora crescendo: si aspetta che si fermi", mezzo == [] and fine == [cresce], (mezzo, fine))
nuovo("vuoto.svg", "")
sv.passo()
ora[0] += 2
check("C5b file vuoto (zero byte) non proposto", sv.passo() == [])
nuovo("copiato.svg", quando=ora[0] - 3600)
sv.passo()
ora[0] += 2
check("C6 file con una data vecchia (copiato o ripristinato, non scaricato adesso) non proposto", sv.passo() == [])
a1, a2 = nuovo("a.svg"), nuovo("b.lbrn2")
sv.passo()
ora[0] += 2
check("C7 più file insieme: tutti, una volta", sorted(sv.passo()) == sorted([a1, a2]))
ora[0] += 15 * 60
nuovo("tardi.svg")
check("C8 passato il tempo previsto si smette di guardare", sv.passo() == [] and not sv.attiva)
manca = S.Sorveglia(os.path.join(DL, "non-esiste"), orologio=lambda: ora[0])
check("C9 cartella che non c'è: nessun errore, la sorveglianza non parte", not manca.attiva and manca.errore
      and manca.passo() == [])


def elenca_rotto():
    raise PermissionError("negato")


sv2 = S.Sorveglia(DL, orologio=lambda: ora[0])
sv2.elenca = elenca_rotto
check("C10 cartella che diventa illeggibile: si smette senza errori", sv2.passo() == [] and not sv2.attiva)

# ===================================================================== D. finestra, menu e fascia
print("D. Finestra")
from freelasercut.ui import main_window as mw  # noqa: E402
from freelasercut.ui import miei_siti_ui as U  # noqa: E402

aperti = []
U.apri_url = lambda u: (aperti.append(u), True)[1]
w = mw.MainWindow()
w.show()
spin(0.2)
strumenti = next(a.menu() for a in w.menuBar().actions() if a.menu() is not None and "Strumenti" in a.text())
voci = [a for a in strumenti.actions()]
i_mh = voci.index(w.acts["makerhub_receive"])
check("D1 «I miei siti» in Strumenti subito sotto le due voci di MakerHub",
      voci[i_mh + 1].menu() is w.m_miei_siti and voci.index(w.acts["makerhub_site"]) == i_mh - 1)
check("D2 elenco vuoto di partenza: nel sottomenu solo «Aggiungi o modifica…» (nessun sito messo dal programma)",
      [a for a in w.m_miei_siti.actions() if not a.isSeparator()] == [w.acts["miei_siti"]] and S.leggi(w.qs) == [])
dlg = w.miei_siti_dialog()
dlg.e_nome.setText("Scatole")
dlg.e_url.setText("festi.info/boxes.py/")
dlg.e_gruppo.setText("Scatole")
ok1 = dlg.aggiungi()
dlg.e_nome.setText("Pericoloso")
dlg.e_url.setText("javascript:alert(1)")
ko1 = dlg.aggiungi()
nota_ko = dlg.nota.text()
dlg.e_nome.setText("Doppio")
dlg.e_url.setText("https://festi.info/boxes.py/")
ko2 = dlg.aggiungi()
dlg.e_nome.setText("Caratteri")
dlg.e_url.setText("https://fonts.esempio.org/")
dlg.e_gruppo.setText("")
ok2 = dlg.aggiungi()
check("D3 finestra: aggiungi; indirizzo non https rifiutato con il motivo; doppione rifiutato", ok1 and ok2
      and not ko1 and not ko2 and "https" in nota_ko and len(dlg.siti) == 2, (ok1, ko1, ko2, ok2, nota_ko))
dlg.tree.setCurrentItem(dlg.tree.topLevelItem(1))
dlg.sposta(-1)
check("D4 sposta su", [s["name"] for s in dlg.siti] == ["Caratteri", "Scatole"])
dlg.e_nome.setText("Caratteri liberi")
dlg.modifica()
check("D5 modifica", dlg.siti[0]["name"] == "Caratteri liberi")
fx = os.path.join(_T, "siti" + S.FILE_EXT)
dlg.esporta_in(fx)
dlg.togli()
check("D6 togli", [s["name"] for s in dlg.siti] == ["Scatole"])
msg = dlg.importa_da(fx)
check("D7 importa dal file esportato: torna quello tolto, il doppione no", len(dlg.siti) == 2 and "Già presenti: 1"
      in msg, msg)
check("D8 finché non si preme OK niente è salvato e il menu non cambia", S.leggi(w.qs) == []
      and len([a for a in w.m_miei_siti.actions() if not a.isSeparator()]) == 1)
dlg.e_cartella.setText(DL)
dlg.accept()
nomi_menu = [a.text() for a in w.m_miei_siti.actions() if not a.isSeparator() and a.text()]
check("D9 con OK: salvato nelle impostazioni, sottomenu rifatto con i siti, il gruppo come titolo e in fondo «Aggiungi»",
      len(S.leggi(w.qs)) == 2 and "Scatole" in nomi_menu and "Caratteri liberi" in nomi_menu
      and nomi_menu[-1] == w.acts["miei_siti"].text() and w.qs.value(S.CHIAVE_CARTELLA) == DL, nomi_menu)
from freelasercut.ui import banco  # noqa: E402

pal = banco.CommandPalette.__new__(banco.CommandPalette)
pal.win = w
banco.CommandPalette.collect(pal)
trovati = [a.text() for a, _ in pal.entries]
check("D10 i siti si trovano con «Cerca un comando»", "Scatole" in trovati and "Caratteri liberi" in trovati)
# clic sul sito → browser + sorveglianza
for f in os.listdir(DL):
    os.remove(os.path.join(DL, f))
sito = next(a for a in w.m_miei_siti.actions() if a.text() == "Scatole" and not a.isSeparator())
sito.trigger()
check("D11 clic su un sito: si apre nel browser di sistema e parte la sorveglianza della cartella scelta",
      aperti == ["https://festi.info/boxes.py/"] and w.miei_siti.timer.isActive()
      and w.miei_siti.sorveglia.cartella == DL, (aperti, w.miei_siti.timer.isActive(),
                                                 getattr(w.miei_siti.sorveglia, "cartella", None), DL))
importati = []
vero_import = w.import_files
w.import_files = lambda paths, **kw: importati.append(list(paths))
scaricato = os.path.join(DL, "scatola.svg")
open(scaricato, "w").write('<svg xmlns="http://www.w3.org/2000/svg" width="10mm" height="10mm"/>')
w.miei_siti.passo()
w.miei_siti.passo() if not w.banner.isVisible() else None
mostrata = w.banner.isVisible() and "scatola.svg" in w.banner_text.text()
check("D12 file scaricato: compare la fascia «Hai scaricato… · Importa», ma niente è importato senza clic",
      mostrata and importati == [], (w.banner_text.text(), importati))
bottoni = [w.banner_buttons.itemAt(i).widget() for i in range(w.banner_buttons.count())]
next(b for b in bottoni if b.text() == "Importa").click()
check("D13 clic su «Importa»: il file passa dalla strada normale di Importa, la fascia si chiude",
      importati == [[scaricato]] and not w.banner.isVisible())
w.show_banner("Allarme di prova", "alarm")
secondo = os.path.join(DL, "altro.png")
from PIL import Image  # noqa: E402

Image.new("L", (4, 4), 0).save(secondo)
w.miei_siti.passo()
w.miei_siti.passo()
check("D14 con un allarme sulla fascia la proposta aspetta e non lo copre", "Allarme" in w.banner_text.text()
      and w.miei_siti.attesa == [secondo], w.miei_siti.attesa)
w._dismiss_banner()
w.miei_siti.proponi()
bottoni = [w.banner_buttons.itemAt(i).widget() for i in range(w.banner_buttons.count())]
next(b for b in bottoni if b.text() == "Non ora").click()
check("D15 tolto l'allarme compare; «Non ora» la chiude senza importare", importati == [[scaricato]]
      and not w.banner.isVisible())
w.miei_siti.sorveglia.fine = 0.0
w.miei_siti.passo()
check("D16 passato il tempo il controllo si ferma (timer spento)", not w.miei_siti.timer.isActive())
from freelasercut import diag  # noqa: E402

try:
    testo = diag.env_text(w)
except Exception:  # noqa: BLE001
    testo = ""
check("D17 l'elenco dei siti e la cartella non vanno nel rapporto per l'assistenza",
      len(testo) > 500 and "festi.info" not in testo and "fonts.esempio" not in testo and DL not in testo)
check("D18 scheda d'aiuto presente", "miei_siti" in __import__("freelasercut.ui.help_texts", fromlist=["x"]).HELP)
w.import_files = vero_import

# ===================================================================== X. guasti
print("X. Guasti messi apposta")
vero = S.controlla_url
S.controlla_url = lambda u: (u.strip(), "") if isinstance(u, str) and u.strip() else ("", "vuoto")
g1 = S.importa(mista, [])
S.controlla_url = vero
check("X1 guasto «schema non controllato»: entrerebbero http:// e javascript: (B3 se ne accorge)",
      any(s["url"].startswith(("http://", "javascript:")) for s in g1["added"]))
ora2 = [5000.0]
sv3 = S.Sorveglia(DL, minuti=1, orologio=lambda: ora2[0])
sv3.fine = float("inf")
ora2[0] += 3600
check("X2 guasto «sorveglianza che non si ferma»: dopo un'ora sarebbe ancora attiva (C8 se ne accorge)",
      sv3.passo() == [] and sv3.attiva)
vera_imp = S.importabile
S.importabile = lambda n: True
DL2 = tempfile.mkdtemp()
sv4 = S.Sorveglia(DL2, orologio=lambda: ora[0])
p_ = os.path.join(DL2, "x.svg.crdownload")
open(p_, "w").write("abc")
os.utime(p_, (ora[0], ora[0]))
sv4.passo()
g3 = sv4.passo()
S.importabile = vera_imp
check("X3 guasto «file parziale proposto»: verrebbe proposto un .crdownload (C3 se ne accorge)", g3 == [p_])
w.editor.dirty = False
ok = sum(results)
print(f"\n[{UI}] {ok}/{len(results)} superati")
esci(0 if ok == len(results) else 1)
